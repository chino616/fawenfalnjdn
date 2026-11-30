"""Standalone RESPONSE-native SM forward run and signed channel audit.

No KN module is imported. Native Slow remains the authority. Default physical
inputs are unchanged; +75ns, full-support fluence and prior-posteff neutrons
are separately labelled controls. No likelihood fit or flavor rescaling.
"""
from pathlib import Path
import argparse
import csv
import json
import shutil
import sys
import numpy as np

ROOT=Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT)]
from examples.COHERENT_CsI.time_resolved_sm import run_benchmark as native
from examples.COHERENT_CsI.time_resolved_sm.response_decomposition import decompose,CHANNELS
from examples.COHERENT_CsI.time_resolved_common.timing_diagnostics import signal_time_weights,neutron_templates
from common.contracts.parameters import IntegrationSettings

FLAVORS=('nu_mu','nu_e','antinu_mu')


def csv_file(path,header,rows):
    with path.open('w',encoding='utf8',newline='') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(header);w.writerows(rows)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output-dir',type=Path,required=True)
    p.add_argument('--resume',action='store_true',help='Resume an unfinished numeric/plot checkpoint only')
    a=p.parse_args();out=a.output_dir.resolve()
    on=ROOT/'workflows/cevns-pyeft/runs/COHERENT_CsI/CsI2021/time_resolved'
    profiles=ROOT/'data/experiments/COHERENT_CsI/CsI2021/time_resolved/analysis_inputs.npz'
    paper=ROOT/'outputs/csi2021_timing_diagnostics_20261117/diagnostics.npz'
    claims,_=native.inputs(on);model=native.build_model(claims)
    official=on/'sources/official'
    source_paths=[Path(model.interaction.responses_json),profiles,paper,
        *[official/f for f in ('dataBeamOnC.txt','dataBeamOnAC.txt','brnPE.txt','brnTrec.txt','ninPE.txt','ninTrec.txt')]]
    fingerprints={str(f):native.sha(f) for f in source_paths}
    settings=IntegrationSettings(n_er=512,n_enu=960,n_observed_bin=256,observed_step=.0625,recoil_min_keV=2.)
    if a.resume:
        record=json.loads((out/'CHECKS.json').read_text('utf8'))
        assert record['status']!='PASS','Final output is preserved; choose a new directory'
        assert record['input_sha256']==fingerprints
        with np.load(out/'native_prediction.npz') as z:d={k:z[k] for k in z.files}
    else:
        if out.exists():p.error('Output directory already exists; choose a new directory')
        print('Recomputing RESPONSE-native SM 512/960/256, step .0625...',flush=True)
        d,report=native.calculate(on,native.LOCAL_TIME,settings,checked_sm=True)
        out.mkdir(parents=True)
        np.savez_compressed(out/'native_prediction.npz',**d)
        native.write_json(out/'native_report.json',report)
        record=dict(status='NATIVE_RECOMPUTED;CHANNEL_AUDIT_PENDING',input_sha256=fingerprints,
            no_KN_calculation=True,no_fit=True,default_shift_ns=0,default_scope='reference_window',default_background='raw')
        native.write_json(out/'CHECKS.json',record)
    with np.load(ROOT/'outputs/csi2021_timing_diagnostics_20261117/diagnostics.npz') as old:
        np.testing.assert_allclose(d['energy_before_time'],old['native_energy_before_time'],atol=2e-10,rtol=2e-12)
    pe,te=d['pe_edges'],d['time_edges_us']
    parts_file=out/'channel_audit.npz'
    # Always rerun channel diagnostics when resuming; numerical baseline is fixed.
    print('Decomposing existing amplitude.pieces; signed channels and five-probe checks...',flush=True)
    energy_channels,recoil_channels,audit=decompose(model,d,settings,sin2thetaW=claims['C_SIN2_PAPER']['value'])
    q=signal_time_weights(profiles,te)[1]
    arrays=dict(pe_edges=pe,time_edges_us=te,energy_channel_counts=energy_channels,**recoil_channels)
    scenario_rows,bin_rows,projection_rows,channel_rows,channel_bin_rows=[],[],[],[],[]
    for scope in ('reference_window','full_support'):
        for shift in (0,75):
            weights,_=signal_time_weights(profiles,te,shift_ns=shift,fluence_scope=scope)
            counts=d['energy_before_time'][...,None]*weights[None,:,None,:]
            channels=energy_channels[...,None]*weights[None,:,None,None,:]
            np.testing.assert_allclose(channels.sum(axis=2),counts,rtol=2e-10,atol=2e-9)
            stem=f'{scope}_{shift:+g}ns'
            arrays[stem+'_target_flavor_counts']=counts
            arrays[stem+'_target_flavor_channel_counts']=channels
            for mode in ('raw','prior_posteff'):
                b=neutron_templates(official,pe,te,shift_ns=shift,mode=mode)
                arrays[stem+'_'+mode+'_BRN']=b['BRN'];arrays[stem+'_'+mode+'_NIN']=b['NIN']
                flavor=counts.sum(axis=(0,2,3));s=float(flavor.sum())
                scenario_rows.append([scope,shift,mode,*flavor,s,b['BRN'].sum(),b['NIN'].sum(),s-341])
                for i in range(9):
                    for j in range(11):
                        bin_rows.append([scope,shift,mode,pe[i],pe[i+1],te[j],te[j+1],*counts[:,:,i,j].sum(axis=0),
                            counts[:,:,i,j].sum(),b['BRN'][i,j],b['NIN'][i,j],d['C_raw'][i,j],d['SS_derived'][i,j]])
                for tag,collapse,edges in [('PE',3,pe),('time_us',2,te)]:
                    vals=counts.sum(axis=(0,collapse));bcollapse=1 if tag=='PE' else 0
                    for i in range(len(edges)-1):
                        projection_rows.append([scope,shift,mode,tag,edges[i],edges[i+1],*vals[:,i],
                            vals[:,i].sum(),b['BRN'].sum(axis=bcollapse)[i],b['NIN'].sum(axis=bcollapse)[i]])
            for it,isotope in enumerate(('Cs133','I127')):
                for jf,flavor in enumerate(FLAVORS):
                    for k,name in enumerate(CHANNELS):
                        channel_rows.append([scope,shift,isotope,flavor,name,channels[it,jf,k].sum()])
            for tag,collapse,edges in [('PE',4,pe),('time_us',3,te)]:
                vals=channels.sum(axis=(0,1,collapse))
                for k,name in enumerate(CHANNELS):
                    for i in range(len(edges)-1):channel_bin_rows.append([scope,shift,tag,name,edges[i],edges[i+1],vals[k,i]])
    # Independently rebuild local C/AC counting covariance, without stored KN arrays.
    ac=np.loadtxt(official/'dataBeamOnAC.txt');mask=(ac[:,0]>=0)&(ac[:,0]<60)&(ac[:,1]>=0)&(ac[:,1]<12)
    ac12=np.histogram(ac[mask,0],bins=pe)[0]
    probability=(np.exp(-.0494*te[:-1])-np.exp(-.0494*te[1:]))/(1-np.exp(-.0494*12))
    np.testing.assert_allclose(ac12[:,None]*probability,d['SS_derived'],atol=2e-12,rtol=2e-14)
    covariance=np.diag(d['C_raw'].ravel())+np.kron(np.diag(ac12),np.outer(probability,probability))
    pp=np.kron(np.eye(9),np.ones((1,11)));pt=np.tile(np.eye(11),(1,9))
    arrays.update(C_raw=d['C_raw'],SS_derived=d['SS_derived'],PE_covariance=pp@covariance@pp.T,time_covariance=pt@covariance@pt.T)
    with np.load(paper) as z:
        arrays.update({k:z[k].copy() for k in z.files if k.startswith('paper_')})
    np.savez_compressed(parts_file,**arrays)
    csv_file(out/'scenario_totals.csv',['fluence_scope','shift_ns','background_mode',*FLAVORS,'SM_events','BRN_events','NIN_events','SM_minus_reference341'],scenario_rows)
    csv_file(out/'predictions_99bins.csv',['fluence_scope','shift_ns','background_mode','PE_low','PE_high','time_low_us','time_high_us',*FLAVORS,'SM_events','BRN','NIN','C_raw','SSB'],bin_rows)
    csv_file(out/'projections.csv',['fluence_scope','shift_ns','background_mode','axis','low','high',*FLAVORS,'SM_events','BRN','NIN'],projection_rows)
    csv_file(out/'channel_totals.csv',['fluence_scope','shift_ns','isotope','flavor','response_channel','signed_events'],channel_rows)
    csv_file(out/'channel_projection_bins.csv',['fluence_scope','shift_ns','axis','response_channel','low','high','signed_events'],channel_bin_rows)
    csv_file(out/'energy_before_time.csv',['isotope','flavor','PE_low','PE_high','events_before_time'],
        ([iso,f,pe[i],pe[i+1],d['energy_before_time'][it,jf,i]] for it,iso in enumerate(('Cs133','I127')) for jf,f in enumerate(FLAVORS) for i in range(9)))
    compare_rows=[]
    for shift in (0,75):
        c=arrays[f'reference_window_{shift:+g}ns_target_flavor_counts'].sum(axis=0)
        for tag,axis,edges in [('PE',2,pe),('time_us',1,te)]:
            local=c.sum(axis=axis);ref=arrays['paper_'+tag+'_component_events'][:3]
            for f in range(3):
                for i in range(len(edges)-1):compare_rows.append([shift,tag,FLAVORS[f],edges[i],edges[i+1],local[f,i],ref[f,i],local[f,i]-ref[f,i]])
    csv_file(out/'paper_component_differences.csv',['shift_ns','axis','flavor','low','high','RESPONSE_events','paper_vector_events','difference_events'],compare_rows)
    # All table coefficients are pinned and inventoried, including zero-contribution channels.
    dbraw=json.loads(Path(model.interaction.responses_json).read_text('utf8'))
    inventory={name:dbraw['nuclei'][key] for name,key in model.interaction.response_keys.items()}
    native.write_json(out/'RESPONSE_TABLES.json',dict(basis=dbraw.get('meta',{}),nuclei=inventory,
        direct_source=str(model.interaction.responses_json),sha256=native.sha(model.interaction.responses_json),
        external_authorship='Local user-selected table; external generation equivalence remains unverified'))
    record.update(status='NUMERICAL_PASS;PDF_VISUAL_QA_PENDING',channel_audit=audit,
        SM_zero_events=float(d['signal_counts'].sum()),
        SM_plus75_events=float(arrays['reference_window_+75ns_target_flavor_counts'].sum()),
        full_support_zero_events=float(arrays['full_support_+0ns_target_flavor_counts'].sum()),
        channel_totals_zero=arrays['reference_window_+0ns_target_flavor_channel_counts'].sum(axis=(0,1,3,4)).tolist(),
        source_scope='analytic DAR energy x ROOT time marginal; not native joint E-time source certification',
        official_onset_verified=False,channel_M_scope='complete M amplitude channel, not the legacy M+c1 truncation',
        code_sha256={str(f):native.sha(f) for f in [Path(__file__),Path(native.__file__),Path(__file__).with_name('response_decomposition.py'),Path(__file__).with_name('plot_response_mainline.py')]})
    assert fingerprints=={str(f):native.sha(f) for f in source_paths}
    native.write_json(out/'CHECKS.json',record)
    shutil.copy2(paper.parent/'VECTOR_EXTRACTION.json',out/'VECTOR_EXTRACTION.json')
    from examples.COHERENT_CsI.time_resolved_sm.plot_response_mainline import draw
    draw(arrays,out)
    shutil.copy2(ROOT/'src/analysis/visualization/themes/PAPER_THEME.json',out/'PAPER_THEME.json')
    print(json.dumps(record,ensure_ascii=False),flush=True)


if __name__=='__main__':main()
