"""Publication figures from frozen saved summaries; no fitting or selection."""
from development import *
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.matplotlib'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

OUT=ROOT.parent/'source'/'figures'
OUT.mkdir(exist_ok=True)
r=json.loads((ROOT/'results.json').read_text())
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.spines.top':False,'axes.spines.right':False,'axes.labelsize':9,'axes.titlesize':10,'legend.fontsize':8,'pdf.fonttype':42})
colors={'ols':'#A4562F','interaction':'#21668C'}

fig,axes=plt.subplots(2,2,figsize=(6.5,4.75),sharey=True,layout='constrained')
for row,yr in enumerate(['2024','2025']):
    for col,kind in enumerate(['month','hour']):
        ax=axes[row,col]
        groups=r['years'][yr][kind]
        xs=np.array([int(x) for x in groups])
        for name,label in [('ols','Additive OLS'),('interaction','Hour x weekday')]:
            vals=[groups[str(x)]['models'][name]['gap_pjm'] for x in xs]
            mean=np.array([v['value'] for v in vals]); lo=np.array([v['low'] for v in vals]); hi=np.array([v['high'] for v in vals])
            ax.plot(xs,mean,color=colors[name],label=label,lw=1.7,ls='--' if name=='ols' else '-')
            ax.fill_between(xs,lo,hi,color=colors[name],alpha=.13)
        ax.axhline(0,color='#555555',lw=.7)
        ax.grid(axis='y',color='#dddddd',lw=.6)
        ax.set_title(f'{yr}: by {kind}',loc='left',fontweight='bold')
        if kind=='month':
            ax.set_xticks(np.arange(1,13),['J','F','M','A','M','J','J','A','S','O','N','D'])
        else: ax.set_xticks([0,4,8,12,16,20,23])
        ax.set_xlabel('Eastern calendar month' if kind=='month' else 'Eastern hour of day')
        if col==0: ax.set_ylabel('MAPE gap to PJM (pp)')
axes[0,0].legend(loc='upper right',frameon=False)
fig.savefig(OUT/'monthly_hourly_gaps.pdf',bbox_inches='tight')
fig.savefig(OUT/'monthly_hourly_gaps.png',dpi=180,bbox_inches='tight')
plt.close(fig)

models=['week','ols','interaction','ridge','lasso','forest','pjm_cutoff']
labels=['Same hour last week','Additive OLS','Interaction regression','Ridge','Lasso','Random forest','PJM cutoff']
fig,axes=plt.subplots(1,2,figsize=(6.5,2.7),sharey=True,layout='constrained')
for ax,metric,title in zip(axes,['mape','gap_pjm'],['2025 MAPE','2025 paired gap to PJM']):
    for j,m in enumerate(models):
        d=r['years']['2025']['primary']['models'][m][metric]
        color='#21668C' if m=='interaction' else '#39725A' if m=='pjm_cutoff' else '#565656'
        ax.errorbar(d['value'],j,xerr=[[d['value']-d['low']],[d['high']-d['value']]],fmt='o',color=color,ms=4,capsize=2,lw=1.2)
    ax.grid(axis='x',color='#dddddd',lw=.6)
    ax.set_title(title,loc='left',fontweight='bold',fontsize=9)
    ax.set_xlabel('MAPE (%)' if metric=='mape' else 'Difference (percentage points)')
    ax.axvline(0,color='#777777',lw=.7)
axes[0].set_yticks(range(len(models)),labels)
axes[0].invert_yaxis()
fig.savefig(OUT/'test_comparison.pdf',bbox_inches='tight')
fig.savefig(OUT/'test_comparison.png',dpi=180,bbox_inches='tight')
plt.close(fig)
print('Saved two vector figures and PNG previews.')
