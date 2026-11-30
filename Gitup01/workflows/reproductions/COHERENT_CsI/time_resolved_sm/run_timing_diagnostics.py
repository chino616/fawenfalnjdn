"""Recompute native SM and direct KN, then audit source timing without fitting.

All cases share a freshly integrated BEFORE-time energy prediction per model.
No repeated cross-section integration is needed for a pure source-time shift.
Paper references are verified vector-extracted marginals, never screenshot
proxies or inferred 99-bin templates. Existing results are never overwritten.
"""
from pathlib import Path
import argparse
import csv
import hashlib
import importlib.util
import json
import shutil
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT)]
from examples.COHERENT_CsI.time_resolved_sm import run_benchmark as native
from examples.COHERENT_CsI.time_resolved_common.timing_diagnostics import (
    signal_time_weights, neutron_templates, SCOPES, BACKGROUND_MODES,
)
from common.contracts.parameters import IntegrationSettings

SHIFTS = (-125, -50, 0, 50, 75, 125)
NAMES = ('nu_mu', 'nu_e', 'antinu_mu', 'BRN', 'NIN')
LABELS = (r'$\nu_\mu$', r'$\nu_e$', r'$\bar\nu_\mu$', 'BRN', 'NIN')


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def module(p, name):
    spec = importlib.util.spec_from_file_location(name, p)
    obj = importlib.util.module_from_spec(spec)
    sys.modules[name] = obj
    spec.loader.exec_module(obj)
    return obj


def csv_file(p, header, rows):
    with p.open('w', encoding='utf8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(header)
        w.writerows(rows)


def key(model, shift, scope, mode):
    return f'{model}_{shift:+g}ns_{scope}_{mode}'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output-dir', type=Path, required=True)
    p.add_argument('--kn-dir', type=Path, default=ROOT.parent / '重构/20261109_CsI2021_time_Skills_物理与最小代码/P07_KN直接计算')
    p.add_argument('--minimal-dir', type=Path, default=ROOT.parent / '重构/20261115_CsI2021_ROOTTime_最小复现/08_minimal')
    p.add_argument('--plot-only', action='store_true', help='Explicit rerender of this diagnostic run; numeric source hashes must match')
    a = p.parse_args()
    out = a.output_dir.resolve()
    on = ROOT / 'workflows/cevns-pyeft/runs/COHERENT_CsI/CsI2021/time_resolved'
    profiles = ROOT / 'data/experiments/COHERENT_CsI/CsI2021/time_resolved/analysis_inputs.npz'
    official = on / 'sources/official'
    paper_source = a.kn_dir / 'paper_component_comparison_20261116/paper_vector_arrays.npz'
    observed = a.minimal_dir / 'output/calculation.npz'
    protected = [profiles, paper_source, observed, a.kn_dir / 'output/calculation.npz',
                 *[official / (s + e) for s in ('brn', 'nin') for e in ('PE.txt', 'Trec.txt')]]
    hashes = {str(f): sha(f) for f in protected}
    if a.plot_only:
        report = json.loads((out / 'RESULTS.json').read_text('utf8'))
        assert report['protected_sources'] == hashes
        report['plot_code_sha256'] = sha(__file__)
        with np.load(out / 'diagnostics.npz') as z:
            arrays = {k: z[k] for k in z.files}
    else:
        if out.exists():
            p.error('Choose a new output directory; old results are preserved')
        settings = IntegrationSettings(n_er=512, n_enu=960, n_observed_bin=256, observed_step=.0625, recoil_min_keV=2.)
        print('Reintegrating full native SM (512/960/256, PE step .0625)...', flush=True)
        d, native_report = native.calculate(on, native.LOCAL_TIME, settings, checked_sm=True)
        kn = module(a.kn_dir / 'core.py', '_kn_timing_diagnostics')
        kn0, before_kn = kn.calculate()
        with np.load(observed) as z:
            for k in ('energy_before_time', 'target_component_counts', 'signal_counts'):
                np.testing.assert_allclose(d[k], z[k], rtol=2e-12, atol=2e-10, err_msg=k)
            arrays = {k: z[k].copy() for k in ('pe_edges', 'time_edges_us', 'C_raw', 'SS_derived', 'PE_covariance', 'time_covariance')}
        with np.load(a.kn_dir / 'output/calculation.npz') as z:
            np.testing.assert_allclose(kn0, z['target_component_counts'], atol=2e-10, rtol=2e-12)
        with np.load(paper_source) as z:
            arrays.update({'paper_' + k: z[k].copy() for k in z.files})
        pe, te = arrays['pe_edges'], arrays['time_edges_us']
        energies = {'native': d['energy_before_time'], 'KN': before_kn}
        total_rows, bin_rows, before_rows, delta_rows, metrics = [], [], [], [], []
        for model, energy in energies.items():
            arrays[model + '_energy_before_time'] = energy
            for it, isotope in enumerate(('Cs133', 'I127')):
                for f in range(3):
                    for i in range(9):
                        before_rows.append([model, isotope, NAMES[f], pe[i], pe[i+1], energy[it, f, i]])
            for scope in SCOPES:
                for shift in SHIFTS:
                    w, q = signal_time_weights(profiles, te, shift_ns=shift, fluence_scope=scope)
                    parts = energy[..., None] * w[None, :, None, :]
                    arrays[f'{model}_{shift:+g}ns_{scope}_target_flavor_counts'] = parts
                    if model == 'native' and shift == 0 and scope == 'reference_window':
                        np.testing.assert_allclose(parts, d['target_component_counts'], rtol=2e-12, atol=2e-10)
                    if model == 'KN' and shift in (0, 75) and scope == 'reference_window':
                        independent, _ = kn.calculate(timing_onset_shift_ns=shift)
                        np.testing.assert_allclose(parts, independent, rtol=2e-12, atol=2e-10)
                    # Independently verify slow overlap integrator vs CDF adapter.
                    source = native.time_source(on, native.time_modules(native.LOCAL_TIME)[1])
                    table = native.time_modules(native.LOCAL_TIME)[0].build_time_weights(source, te,
                        efficiency=native.time_modules(native.LOCAL_TIME)[0].CsITimeEfficiency(),
                        shift_us=shift/1000., template_normalization='reference_window',
                        energy_fluence_scope=scope, reference_window_us=[0, 6])
                    np.testing.assert_allclose(w, table.effective_weights, rtol=0, atol=2e-14)
                    np.testing.assert_allclose(q, d['time_reference_fractions'], rtol=0, atol=2e-14)
                    for mode in BACKGROUND_MODES:
                        b = neutron_templates(official, pe, te, shift_ns=shift, mode=mode)
                        comp = np.concatenate([parts.sum(axis=0), b['BRN'][None], b['NIN'][None]])
                        arrays[key(model, shift, scope, mode)] = comp
                        totals = comp.sum(axis=(1, 2))
                        total_rows.append([model, shift, scope, mode, *totals, totals[:3].sum(), totals[:3].sum()-341., totals.sum()])
                        basew, _ = signal_time_weights(profiles, te, fluence_scope=scope)
                        baseb = neutron_templates(official, pe, te, mode=mode)
                        baseline = np.concatenate([(energy[...,None]*basew[None,:,None,:]).sum(axis=0), baseb['BRN'][None], baseb['NIN'][None]])
                        for tag, collapse, edges in [('PE', 2, pe), ('time_us', 1, te)]:
                            values, zero = comp.sum(axis=collapse), baseline.sum(axis=collapse)
                            for f in range(5):
                                for i in range(len(edges)-1):
                                    bin_rows.append([model, shift, scope, mode, tag, NAMES[f], edges[i], edges[i+1], values[f,i]])
                                    delta_rows.append([model, shift, scope, mode, tag, NAMES[f], edges[i], edges[i+1], values[f,i]-zero[f,i]])
                        prompt = comp[0].sum(axis=0)
                        ref = arrays['paper_time_us_component_events'][0]
                        metrics.append(dict(model=model, shift_ns=shift, scope=scope, background_mode=mode,
                            prompt_events=float(prompt.sum()), paper_prompt_events=float(ref.sum()),
                            prompt_L1_events=float(abs(prompt-ref).sum()),
                            prompt_normalized_shape_L1=float(abs(prompt/prompt.sum()-ref/ref.sum()).sum()),
                            peak_bin_us=te[int(np.argmax(prompt/np.diff(te))):int(np.argmax(prompt/np.diff(te)))+2].tolist()))
        # Exactly the existing raw and separately selected post-eff prior convention.
        raw = arrays[key('native', 0, 'reference_window', 'raw')]
        np.testing.assert_allclose(raw[3:].sum(axis=(1,2)), [27.423762642, 6.908564687], atol=1e-8, rtol=0)
        np.testing.assert_allclose(arrays[key('KN', 0, 'reference_window', 'prior_posteff')][3:].sum(axis=(1,2)), [18.4,5.6], atol=1e-12, rtol=0)
        for model in energies:
            z0=arrays[key(model, 0, 'reference_window', 'raw')][:3]
            zf=arrays[key(model, 0, 'full_support', 'raw')][:3]
            np.testing.assert_allclose(zf,z0*q[:,None,None],atol=2e-10,rtol=2e-12)
        assert {str(f):sha(f) for f in protected} == hashes
        out.mkdir(parents=True)
        np.savez_compressed(out/'diagnostics.npz', **arrays)
        native.write_json(out/'native_reintegration_report.json', native_report)
        csv_file(out/'totals.csv', ['model','shift_ns','fluence_scope','background_mode',*NAMES,'SM_events','SM_minus_reference341','signal_plus_neutrons'], total_rows)
        csv_file(out/'energy_before_time.csv', ['model','isotope','flavor','PE_low','PE_high','events_before_time'], before_rows)
        csv_file(out/'component_bins.csv', ['model','shift_ns','fluence_scope','background_mode','axis','component','low','high','events'], bin_rows)
        csv_file(out/'bin_changes_from_zero_shift.csv', ['model','shift_ns','fluence_scope','background_mode','axis','component','low','high','delta_events'], delta_rows)
        report = dict(status='NUMERICAL_PASS;PDF_VISUAL_QA_PENDING', default_shift_ns=0, default_background_mode='raw',
            default_fluence_scope='reference_window', shifts_ns=SHIFTS, scopes=SCOPES, background_modes=BACKGROUND_MODES,
            nominal_native_SM_events=float(raw[:3].sum()), nominal_KN_events=float(kn0.sum()),
            native_before_time_events=float(energies['native'].sum()),
            native_full_support_events=float(arrays[key('native',0,'full_support','raw')][:3].sum()),
            no_fit=True, no_flavor_rescaling=True, SSB_unchanged=True, nominal_q_fixed=q.tolist(),
            official_onset_verified=False, paper_source='Original Fig.1 vector extraction; primary embedded geometry verified in VECTOR_EXTRACTION.json',
            screenshot_proxy_used=False, paper_signal_vs_text306_unresolved=True,
            reference341_scope='Published SM reference; different nuclear/model/time conventions, not a calibration target',
            prompt_metrics=metrics, protected_sources=hashes, driver_sha256=sha(__file__),
            code_sha256={str(f):sha(f) for f in [Path(native.__file__),Path(kn.__file__),
                ROOT/'workflows/reproductions/COHERENT_CsI/time_resolved_common/timing_diagnostics.py',
                ROOT/'workflows/reproductions/COHERENT_CsI/time_resolved_common/time_acceptance.py']})
        shutil.copy2(paper_source.parent/'VECTOR_EXTRACTION.json', out/'VECTOR_EXTRACTION.json')
    native.write_json(out/'RESULTS.json',report)  # numeric checkpoint survives plot/QA failures
    plot(arrays, out)
    shutil.copy2(ROOT/'src/analysis/visualization/themes/PAPER_THEME.json',out/'PAPER_THEME.json')
    native.write_json(out/'RESULTS.json',report)
    (out/'captions.txt').write_text(
        'Unfitted native SM and direct KN timing diagnostics versus COHERENT 2110.07730v2 Fig.1. '
        'Positive 75 ns delays the signal and BRN/NIN source distributions; observation bins, time efficiency and nominal reference denominators stay fixed. '
        'SSB and observed C/AC counts remain unchanged. Nominal defaults are 0 ns, reference-window fluence and raw neutron tables. '
        'Stacked figures explicitly select prior_posteff neutron normalization for comparison: zero-shift accepted ROI totals 18.4/5.6. '
        'This convention and a +75 ns shift are diagnostic controls, not certified author settings or a fitted onset. '
        'Paper curves and asymmetric error bars are vector-extracted; open local data markers use projected C/AC counting covariance only. '
        'Paper best-fit component curves are model quantities, not independently measured flavor samples. '
        'Paper visible signal integrates to about 312.59, differing from text 306+/-20; retained without rescaling. '
        'Prompt discrepancy measures are absolute bin/shape differences, not likelihood, chi-square or significances.\n',encoding='utf8')
    print(json.dumps({k:report[k] for k in ['nominal_native_SM_events','nominal_KN_events','native_full_support_events','status']}),flush=True)


def plot(z,out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    from matplotlib.ticker import AutoMinorLocator
    from analysis.visualization.themes.plot_template import configure,load_theme
    theme=load_theme();configure(theme)
    ink=theme.cfg['colors']['ink']
    colors=[theme.palette[i]['color'] for i in range(5)]
    fills=[theme.palette[i]['bar_fill'] for i in range(5)]
    # Stable identity: mu=0, e=1, antimu=2, BRN=3, NIN=4.
    pe,te=z['pe_edges'],z['time_edges_us']
    def style(ax,tag,last=True):
        ax.grid(axis='y',color=theme.cfg['colors']['grid'],lw=.45,zorder=0)
        ax.tick_params(which='both',direction='in',top=True,right=True)
        ax.xaxis.set_minor_locator(AutoMinorLocator(2));ax.yaxis.set_minor_locator(AutoMinorLocator(2))
        ax.set_xlim(0,60 if tag=='PE' else 6)
        if last:ax.set_xlabel('Reconstructed photoelectrons [PE]' if tag=='PE' else r'Reconstructed time [$\mu\mathrm{s}$]')
        else:ax.tick_params(labelbottom=False)
    def save(fig,name):
        fig.canvas.draw();rr=fig.canvas.get_renderer()
        for ax in fig.axes:
            for text in [ax._left_title,ax.xaxis.label,ax.yaxis.label,*ax.get_xticklabels(),*ax.get_yticklabels()]:
                if text.get_visible() and text.get_text():
                    bb=text.get_window_extent(rr)
                    assert bb.x0>=0 and bb.y0>=0 and bb.x1<=fig.bbox.x1 and bb.y1<=fig.bbox.y1,(name,text.get_text())
        for legend in fig.legends:
            bb=legend.get_window_extent(rr)
            assert all(not bb.overlaps(ax.get_tightbbox(rr)) for ax in fig.axes),name+' legend overlap'
        for ext in ('pdf','png','svg'):fig.savefig(out/(name+'.'+ext),dpi=300,bbox_inches=None)
        plt.close(fig)
    for model in ('KN','native'):
        fig,axs=plt.subplots(2,2,figsize=(180/25.4,145/25.4))
        fig.subplots_adjust(left=.095,right=.985,bottom=.10,top=.80,wspace=.30,hspace=.33)
        for row,shift in enumerate((0,75)):
            comp=z[key(model,shift,'reference_window','prior_posteff')]
            for col,(tag,edges,axis) in enumerate([('PE',pe,2),('time_us',te,1)]):
                ax=axs[row,col];w=np.diff(edges);x=(edges[:-1]+edges[1:])/2;v=comp.sum(axis=axis);b=np.zeros_like(w)
                # Same physical stack order as source: neutron, mu, antimu, e.
                for f in (3,4,0,2,1):
                    ax.bar(edges[:-1],v[f]/w,width=w,align='edge',bottom=b,zorder=2,**theme.bar_style(f))
                    b+=v[f]/w
                ax.stairs(b,edges,color=ink,lw=1.1,zorder=3)
                ref=z['paper_'+tag+'_component_events'].sum(axis=0)
                ax.stairs(ref/w,edges,color=ink,lw=1.2,ls='--',zorder=4)
                ax.errorbar(x,z['paper_'+tag+'_data_density'],yerr=[z['paper_'+tag+'_data_error_minus_density'],z['paper_'+tag+'_data_error_plus_density']],fmt='o',color=ink,ms=2.7,capsize=1.5,elinewidth=.65,zorder=6)
                obs=(z['C_raw']-z['SS_derived']).sum(axis=axis-1)
                sigma=np.sqrt(np.diag(z['PE_covariance' if col==0 else 'time_covariance']))
                ax.errorbar(x,obs/w,yerr=sigma/w,fmt='s',color=colors[1],mfc='white',ms=2.6,capsize=1.4,elinewidth=.6,zorder=5)
                ax.set_title(f'({chr(97+2*row+col)}) {model}, '+(r'$\Delta t=0$ ns' if shift==0 else r'$\Delta t=+75$ ns (diagnostic)'),loc='left',pad=5,fontsize=9)
                ax.set_ylabel('Events / PE' if col==0 else r'Events / $\mu\mathrm{s}$')
                style(ax,tag)
        handles=[Patch(facecolor=fills[i],label=LABELS[i]) for i in range(5)]
        handles += [Line2D([],[],color=ink,lw=1.1,label='Local total'),Line2D([],[],color=ink,ls='--',lw=1.2,label='Paper prediction'),
            Line2D([],[],color=ink,marker='o',ls='none',ms=3,label='Paper residual'),Line2D([],[],color=colors[1],marker='s',mfc='white',ls='none',ms=3,label=r'Local $C-\widehat{\mathrm{SSB}}$')]
        fig.legend(handles=handles,loc='upper center',bbox_to_anchor=(.53,.995),ncol=5,fontsize=8)
        fig.text(.54,.862,'Reference-window fluence; BRN/NIN prior_posteff; unfitted',ha='center',fontsize=8)
        save(fig,'Figure_'+('Native' if model=='native' else 'KN')+'_Stacked_Comparison')
    fig,axs=plt.subplots(2,2,figsize=(180/25.4,130/25.4))
    fig.subplots_adjust(left=.105,right=.985,bottom=.13,top=.83,wspace=.32,hspace=.48)
    ref=z['paper_time_us_component_events'][0];w=np.diff(te)
    for col,model in enumerate(('KN','native')):
        ax,delta=axs[:,col]
        for shift,ls,color in [(0,':',colors[0]),(75,'-',colors[1])]:
            prompt=z[key(model,shift,'reference_window','raw')][0].sum(axis=0)
            ax.stairs(prompt/w,te,color=color,ls=ls,lw=1.4)
            delta.stairs(prompt-ref,te,color=color,ls=ls,lw=1.3)
        ax.stairs(ref/w,te,color=ink,ls='--',lw=1.1)
        ax.set_title(f'({chr(97+col)}) {model}: prompt '+r'$\nu_\mu$ (early window)',loc='left',fontsize=9)
        ax.set_ylabel(r'Events / $\mu\mathrm{s}$');style(ax,'time_us');ax.set_xlim(0,1.25);ax.set_xticks(np.arange(0,1.251,.25))
        delta.axhline(0,color=ink,lw=.6);delta.set_ylabel('Local - paper [events/bin]',fontsize=8.5)
        delta.set_title(f'({chr(99+col)}) All 11 time bins',loc='left',fontsize=9);style(delta,'time_us')
    fig.legend([Line2D([],[],color=colors[0],ls=':',lw=1.4),Line2D([],[],color=colors[1],lw=1.4),Line2D([],[],color=ink,ls='--',lw=1.1)],
        ['0 ns (default)','+75 ns (diagnostic)','Paper Fig.1 component'],loc='upper center',bbox_to_anchor=(.54,.99),ncol=2,fontsize=8)
    save(fig,'Figure_Prompt_Timing_Comparison')
    fig,axs=plt.subplots(4,2,figsize=(180/25.4,205/25.4))
    fig.subplots_adjust(left=.10,right=.985,bottom=.08,top=.89,wspace=.30,hspace=.48)
    for row in range(4):
        for col,(tag,edges,axis) in enumerate([('PE',pe,2),('time_us',te,1)]):
            ax=axs[row,col];w=np.diff(edges)
            for shift,ls in [(0,':'),(75,'-')]:
                c=z[key('KN',shift,'reference_window','prior_posteff')].sum(axis=axis)
                vals=c[row] if row<3 else c[3:].sum(axis=0)
                ax.stairs(vals/w,edges,color=colors[row],ls=ls,lw=1.5)
            ax.stairs(z['paper_'+tag+'_component_events'][row]/w,edges,color=ink,ls='--',lw=1.1)
            ax.set_title(f'({chr(97+2*row+col)}) '+(LABELS[row] if row<3 else 'BRN + NIN'),loc='left',pad=5)
            ax.set_ylabel('Events / PE' if col==0 else r'Events / $\mu\mathrm{s}$');ax.set_ylim(bottom=0);style(ax,tag,row==3)
    fig.legend([Line2D([],[],color=ink,ls=':',lw=1.5),Line2D([],[],color=ink,lw=1.5),Line2D([],[],color=ink,ls='--',lw=1.1)],
        ['KN, 0 ns (default)','KN, +75 ns (diagnostic)','Paper Fig.1 component'],loc='upper center',bbox_to_anchor=(.54,.99),ncol=2,fontsize=8)
    fig.text(.54,.925,'Reference-window fluence; neutrons: prior_posteff; no flavor rescaling',ha='center',fontsize=8)
    save(fig,'Figure_KN_Component_Comparison')


if __name__=='__main__':
    main()
