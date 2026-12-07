import json, numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt, matplotlib.dates as mdates
from scipy import stats
A='/workspace/twitch_index/analysis'
C=pd.read_pickle(f'{A}/_cache.pkl'); ex=C['ex']; fresh=C['fresh']; meta=C['meta']
m=pd.read_csv(f'{A}/merged_dataset.csv'); gp=pd.read_csv(f'{A}/game_level_fresh_panel.csv',keep_default_na=False)
gp['hours']=pd.to_numeric(gp.hours,errors='coerce'); gp['share']=pd.to_numeric(gp.share,errors='coerce')
ev=pd.read_csv(f'{A}/event_study.csv'); tr=pd.read_csv(f'{A}/share_trend_vs_stock.csv')

# ---- aggregate material launch events
MAT=["Fire Emblem: Fortune's Weave launch",'Graveyard Keeper II launch','SILENT HILL: Townfall early access','CONTROL Resonant full launch',
     'Witcher 3 Remastered launch','Transport Fever 3 launch','ACE COMBAT 8 early access','AION 2 global early access']
agg=[]
for col in ['CAR[-5,-1]','AR[0]','CAR[0,+1]','CAR[+1,+3]','CAR[0,+5]']:
    v=ev[ev.event.isin(MAT)][col].dropna(); z=ev[ev.event.isin(MAT)][col+'_z'].dropna()
    t,p=stats.ttest_1samp(v,0)
    agg.append(dict(window=col,n_events=len(v),mean_CAR=v.mean(),median_CAR=v.median(),t_stat=t,p=p,mean_z=z.mean(),stouffer_z=z.sum()/np.sqrt(len(z))))
agg=pd.DataFrame(agg); agg.to_csv(f'{A}/event_study_aggregate.csv',index=False); print(agg.round(4))
e2=ev[ev.event.isin(MAT)].copy()
rho,p=stats.spearmanr(np.log(e2.peak_twitch_hours),e2['CAR[0,+5]']); print('peak twitch vs CAR[0,+5]',rho,p,len(e2))
rho1,p1=stats.spearmanr(np.log(e2.peak_twitch_hours),e2['CAR[0,+1]']); print('peak twitch vs CAR[0,+1]',rho1,p1)
json.dump(dict(peak_vs_car05=[rho,p,len(e2)],peak_vs_car01=[rho1,p1,len(e2)]),open(f'{A}/_extras.json','w'))

# ---- per-game signals for big single titles
BIG={'grand theft auto v':'TTWO','league of legends':'0700.HK','valorant':'0700.HK','world of warcraft':'MSFT','minecraft':'MSFT','overwatch':'MSFT',
     'wardogs':'EVPL.L','aion 2':'036570.KS','marvel rivals':'NTES','pubg: battlegrounds':'259960.KS','roblox':'RBLX','valheim':'COFFEE-B.ST',
     'rainbow six siege':'UBI.PA','arc raiders':'3659.T','black desert':'263750.KQ','street fighter 6':'9697.T'}
rows=[]
for g,t in BIG.items():
    s=gp[gp.game_key==g].set_index('date').share.reindex(fresh)
    d=np.log(s).diff()
    mm=m[m.ticker==t].set_index('date')
    for yc in ['exret_coinc_span','exret_lead1']:
        mm2=mm[mm.lead_unique] if 'lead' in yc else mm
        j=pd.concat([d.rename('x'),mm2[yc].rename('y')],axis=1).dropna()
        if len(j)>=6:
            r,pv=stats.spearmanr(j.x,j.y); rows.append(dict(game=g,ticker=t,target=yc,n=len(j),spearman=r,p=pv))
bg=pd.DataFrame(rows); bg.to_csv(f'{A}/leadlag_big_titles.csv',index=False); print(bg.sort_values('p').round(3).to_string())

# ---- charts (dark theme matching output/twitch_index.html)
BG='#0e0e10'; PANEL='#18181b'; TXT='#efeff1'; MUT='#adadb8'; ACC='#9146ff'; UP='#00c853'; DN='#ff5252'; GRID='#2a2a2e'
plt.rcParams.update({'figure.facecolor':BG,'axes.facecolor':PANEL,'axes.edgecolor':GRID,'axes.labelcolor':MUT,'xtick.color':MUT,'ytick.color':MUT,
    'text.color':TXT,'axes.titlecolor':TXT,'grid.color':GRID,'font.size':9,'axes.titlesize':10})
PAN=[("Marvel's Wolverine launch","marvel's wolverine",{}),("Fire Emblem: Fortune's Weave launch","fire emblem: fortune's weave",{}),
     ('WARDOGS Early Access (pre-sample)','wardogs',{'2026-09-15':'H1 results','2026-09-30':'trading upd.'}),
     ('Graveyard Keeper II launch','graveyard keeper ii',{'2026-09-24':'H1 results'}),('SILENT HILL: Townfall early access','silent hill: townfall',{}),
     ('CONTROL Resonant full launch','control resonant',{}),('Witcher 3 Remastered launch','the witcher 3: wild hunt remastered',{}),
     ('ACE COMBAT 8 early access','ace combat 8: wings of theve',{}),('AION 2 global early access','aion 2',{'2026-10-05':'global launch'})]
START={"Marvel's Wolverine launch":'2026-09-15',"Fire Emblem: Fortune's Weave launch":'2026-09-17','WARDOGS Early Access (pre-sample)':'2026-09-10','Graveyard Keeper II launch':'2026-09-22',
 'SILENT HILL: Townfall early access':'2026-09-22','CONTROL Resonant full launch':'2026-09-24','Witcher 3 Remastered launch':'2026-09-29','ACE COMBAT 8 early access':'2026-09-29','AION 2 global early access':'2026-09-30'}
fig,axs=plt.subplots(3,3,figsize=(15,10.5)); axs=axs.ravel()
for ax,(name,gk,notes) in zip(axs,PAN):
    row=ev[ev.event==name].iloc[0]; t=row.ticker
    r=ex[t].copy(); r.index=[pd.Timestamp(i.date()) for i in r.index]; r=r[r.index>='2026-09-01']
    cum=(np.exp(r.cumsum())-1)*100
    ax2=ax.twinx(); ax2.set_zorder(0); ax.set_zorder(1); ax.patch.set_visible(False)
    h=gp[gp.game_key==gk].set_index('date').hours.reindex(fresh)
    ax2.bar(pd.to_datetime(h.index)-pd.Timedelta(hours=12),h.fillna(0)/1e3,width=0.8,color=ACC,alpha=0.35,label='Twitch hrs (k), 24h to scrape')
    ax2.set_ylabel('Twitch watch hours (k)',color=ACC); ax2.tick_params(axis='y',colors=ACC); ax2.spines[:].set_visible(False)
    ax.plot(cum.index,cum.values,color=TXT,lw=1.8,marker='o',ms=2.5)
    ax.axhline(0,color=GRID,lw=1); ax.axvline(pd.Timestamp(START[name]),color='#ffb300',ls='--',lw=1.2)
    for d,lab in notes.items():
        ax.axvline(pd.Timestamp(d),color=MUT,ls=':',lw=1); ax.text(pd.Timestamp(d),ax.get_ylim()[1],lab,color=MUT,fontsize=7,rotation=90,va='top',ha='right')
    ax.set_title(f"{name.replace(' (pre-sample)','')}\n{t} cum. excess vs {m[m.ticker==t].benchmark.iloc[0]} | CAR[0,+1]={row['CAR[0,+1]']*100:+.1f}% (z={row['CAR[0,+1]_z']:+.1f})",fontsize=9)
    ax.set_ylabel('cum. excess return %'); ax.grid(alpha=.4); ax.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d')); ax.set_xlim(pd.Timestamp('2026-09-01'),pd.Timestamp('2026-10-07'))
fig.suptitle('Event study: launches of listed-owner games — stock excess return (line) vs Twitch watch hours on fresh SullyGnome days (bars). Yellow = launch/early access.',color=TXT,fontsize=11)
fig.tight_layout(rect=[0,0,1,0.96]); fig.savefig(f'{A}/event_study.png',dpi=130); plt.close(fig)

# chart 2: share trends + scatter
fig,(a1,a2)=plt.subplots(1,2,figsize=(15,5.6))
COL={'MSFT':'#00a4ef','0700.HK':'#1aad19','TTWO':'#ffb300','EVPL.L':'#ff5252','036570.KS':ACC,'6758.T':'#e0e0e0','9766.T':'#ff80ab','NTES':'#26c6da'}
for t,c in COL.items():
    g=m[m.ticker==t].sort_values('date'); a1.plot(pd.to_datetime(g.date),(g.share*100).where(g.share>0),marker='o',ms=3,color=c,label=f"{t} ({g.owner.iloc[0].split(' (')[0]})")
a1.set_yscale('log'); a1.set_ylabel('share of top-100 Twitch watch hours, % (log)'); a1.set_title('Share of Twitch viewership by listed owner (fresh days only)')
a1.legend(fontsize=7,facecolor=PANEL,edgecolor=GRID,labelcolor=TXT,ncol=4,loc='upper center',bbox_to_anchor=(0.5,-0.08)); a1.text(0.01,0.02,'gaps = no owned game in top-100 that day',transform=a1.transAxes,color=MUT,fontsize=7); a1.grid(alpha=.4); a1.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d'))
d=tr.dropna(subset=['log_share_slope_per_obs'])
a2.scatter(d.log_share_slope_per_obs*100,d.cum_excess_return*100,color=ACC,s=30+2000*d.mean_share,alpha=.8,edgecolor=TXT,lw=.5)
for _,r in d.iterrows(): a2.annotate(r.ticker,(r.log_share_slope_per_obs*100,r.cum_excess_return*100),fontsize=7,color=MUT,xytext=(3,3),textcoords='offset points')
rho,p=stats.spearmanr(d.log_share_slope_per_obs,d.cum_excess_return)
a2.axhline(0,color=GRID); a2.axvline(0,color=GRID); a2.grid(alpha=.4)
a2.set_xlabel('Twitch share trend: slope of log share per fresh obs (%)'); a2.set_ylabel(f'cum. excess return {fresh[0]} -> {fresh[-1]} (%)')
a2.set_title(f'Viewership-share trend vs stock excess return (n={len(d)}): Spearman rho={rho:+.2f}, p={p:.2f}')
fig.tight_layout(); fig.savefig(f'{A}/share_vs_excess.png',dpi=130); plt.close(fig)
print('charts ok')
