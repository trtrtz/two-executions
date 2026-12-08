"""Reproduce: python3 -m benchmarks.compare (three alternating-order repetitions)."""
import hashlib,json,platform,statistics
from pathlib import Path
from datetime import datetime, timezone
import z3
from twoexec import parse,analyze,Limits
from twoexec.baseline import analyze as baseline

def cases():
    for p in sorted(Path('benchmarks').glob('*.tiny')):
        for bound in (0,2,4,8):
            yield p.stem+f'/bound={bound}',p.read_text(),bound
    for visibility in ('public','secret'):
        for n in (1,2,4,6,8):
            yield f'{visibility}_branches/{n}', '\n'.join(f'{visibility} b{i}: bool' for i in range(n))+'\n'+'\n'.join(f'if b{i}:\n    pass' for i in range(n)),8
    yield 'mixed_public_secret/6', '\n'.join(f'public b{i}: bool' for i in range(6))+'\nsecret s: bool\n'+'\n'.join(f'if b{i}:\n    pass' for i in range(6))+'\nif s:\n    pass',8

def main():
    out=Path('experiment');out.mkdir(exist_ok=True)
    rows=[]; summaries=[]
    for name,source,bound in cases():
        p=parse(source); group=[]
        for trial in range(3):
            order=('baseline','optimized') if trial%2==0 else ('optimized','baseline')
            for mode in order:
                r=(baseline if mode=='baseline' else analyze)(p,Limits(loop_bound=bound))
                row=dict(case=name,trial=trial+1,mode=mode,**r);rows.append(row);group.append(row)
                if r['witness']: assert r['witness']['replay_validated']
        assert len({(r['status'],tuple(r['reasons']),r['stats']['paths']) for r in group})==1,name
        entry={'case':name,'source':source,'status':group[0]['status']}
        for mode in ('baseline','optimized'):
            selected=[r for r in group if r['mode']==mode]; times=[r['stats']['seconds'] for r in selected]
            entry[mode]={'median_seconds':statistics.median(times),'min_seconds':min(times),'max_seconds':max(times),'stats':selected[0]['stats']}
        entry['speedup']=entry['baseline']['median_seconds']/entry['optimized']['median_seconds'];summaries.append(entry)
        print(name,round(entry['speedup'],2),flush=True)
        (out/'raw.json').write_text(json.dumps(rows,indent=2))
    metadata=dict(date_utc=datetime.now(timezone.utc).isoformat(),python=platform.python_version(),z3=z3.get_version_string(),platform=platform.platform(),repetitions=3,method='Sequential in one process, alternating mode order by repetition; no warmup exclusion; analyzer wall time includes replay, excludes parsing; no confidence intervals.',sha256={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in Path('twoexec').glob('*.py')})
    (out/'summary.json').write_text(json.dumps(dict(metadata=metadata,results=summaries),indent=2))
    lines=['# Measured baseline versus optimized results','',metadata['method'],'',f"Python {metadata['python']}; Z3 {metadata['z3']}; {metadata['platform']}.",'', '| Case | Status | Baseline median ms (min–max) | Optimized median ms (min–max) | Speedup | Candidate pairs | Pruned | Full queries, baseline → optimized |','|---|---|---:|---:|---:|---:|---:|---:|']
    for r in summaries:
        a,b=r['baseline'],r['optimized'];fmt=lambda x:f"{x['median_seconds']*1000:.2f} ({x['min_seconds']*1000:.2f}–{x['max_seconds']*1000:.2f})"
        lines.append(f"| {r['case']} | {r['status']} | {fmt(a)} | {fmt(b)} | {r['speedup']:.2f}× | {b['stats']['pairs']} | {b['stats']['pairs_pruned']} | {a['stats']['pairs']} → {b['stats']['pair_solver_calls']} |")
    (out/'RESULTS.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':main()
