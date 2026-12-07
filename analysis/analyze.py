"""Twitch Index x listed-owner stock analysis. Run: .venv/bin/python analysis/analyze.py"""
import json, glob, os, re, math, warnings
import numpy as np, pandas as pd
from scipy import stats
warnings.filterwarnings('ignore')
ROOT='/workspace/twitch_index'; A=f'{ROOT}/analysis'
rng=np.random.default_rng(42)
def norm(s): return re.sub(r'\s+',' ',s.casefold().strip())

# ---------------- load snapshots ----------------
rows=[]; meta={}
for f in sorted(glob.glob(f'{ROOT}/data/snapshots/*.json')):
    d=json.load(open(f)); dt=d['snapshot_date']
    meta[dt]=pd.Timestamp(d['generated_at']).tz_convert('America/New_York').tz_localize(None)
    for r in d['games']:
        rows.append(dict(date=dt, game_key=norm(r['game']), game=r['game'], hours=r.get('twitch_hours_1d'),
            yt_score=r.get('youtube_score'), yt_new=r.get('youtube_new_videos'), yt_units=r.get('youtube_view_units')))
snap=pd.DataFrame(rows)
# merge case-variant duplicates within a day (e.g. 'AION 2'/'Aion 2'): keep max hours
snap=snap.sort_values('hours',ascending=False).groupby(['date','game_key'],as_index=False).first()
dates=sorted(snap.date.unique())

# ---------------- detect duplicate (stale SullyGnome) days ----------------
dup_info=[]; fresh=[]
prev=None
for dt in dates:
    h=snap[snap.date==dt].set_index('game_key').hours.dropna(); h=h[h>0]
    if prev is None: frac=0.0
    else:
        common=h.index.intersection(prev.index); frac=float((h[common]==prev[common]).mean()) if len(common) else 0
    is_dup=frac>0.9
    dup_info.append(dict(date=dt, scrape_et=str(meta[dt]), identical_frac=round(frac,3), fresh=not is_dup))
    if not is_dup: fresh.append(dt)
    prev=h
dup_df=pd.DataFrame(dup_info); dup_df.to_csv(f'{A}/fresh_day_detection.csv',index=False)
print('fresh days:',fresh)

# ---------------- map ----------------
gmap=pd.read_csv(f'{A}/game_ticker_map.csv',keep_default_na=False)
snap=snap.merge(gmap[['game_key','ticker','status','ultimate_owner','local_benchmark']],on='game_key',how='left')
listed=gmap[gmap.ticker!=''][['ticker','ultimate_owner','exchange','local_benchmark']].drop_duplicates('ticker').set_index('ticker')

# totals (all top-100 rows incl. categories & private) per day
tot=snap.groupby('date').hours.sum()
fs=snap[snap.date.isin(fresh)].copy()
fs['share']=fs.hours/fs.date.map(tot)

# ticker aggregates per fresh day (missing game = 0 hours that day, i.e. below top-100 cutoff)
tk=fs[fs.ticker!=''].groupby(['ticker','date']).agg(hours=('hours','sum'),n_games=('hours','count')).reset_index()
full=pd.MultiIndex.from_product([listed.index,fresh],names=['ticker','date'])
tk=tk.set_index(['ticker','date']).reindex(full).reset_index(); tk['hours']=tk.hours.fillna(0); tk['n_games']=tk.n_games.fillna(0)
tk['total_hours']=tk.date.map(tot); tk['share']=tk.hours/tk.total_hours
tk=tk.sort_values(['ticker','date'])
def dlog(s):
    l=np.log(s.where(s>0)); return l-l.shift(1)
tk['dlog_hours']=tk.groupby('ticker').hours.transform(dlog)
tk['dlog_share']=tk.groupby('ticker').share.transform(dlog)
tk['prev_date']=tk.groupby('ticker').date.shift(1)

# ---------------- prices ----------------
px=pd.read_csv(f'{A}/_prices_raw.csv',index_col=0,parse_dates=True)
def close_et_hm(t):
    if t.endswith(('.T','.KS','.KQ')) or t in ('^N225','^KS11','^KQ11'): return (2,30)
    if t.endswith('.HK') or t=='^HSI': return (4,0)
    if t.endswith('.SZ'): return (3,0)
    if t.endswith(('.PA','.ST','.MI','.WA','.HE','.L')) or t in ('^FCHI','^OMX','^FTSE','^FTAI','^OMXH25','^STOXX'): return (11,30)
    return (16,0)
NOW=pd.Timestamp.now(tz='America/New_York').tz_localize(None)
def series(t):
    s=px[t].dropna().copy(); h,m=close_et_hm(t)
    s.index=[pd.Timestamp(d.date())+pd.Timedelta(hours=h,minutes=m) for d in s.index]
    return s[s.index<=NOW]   # drop sessions not yet closed (US/EU on 2026-10-06)
logret={}
for t in px.columns:
    s=series(t)
    if len(s): logret[t]=np.log(s).diff().dropna()
def excess(t,bench=None):
    b=bench or listed.loc[t,'local_benchmark']
    r=logret[t]; rb=logret[b]
    # align on calendar date (bench shares the stock's exchange calendar)
    rb2=rb.copy(); rb2.index=[pd.Timestamp(i.date()) for i in rb2.index]
    out=r.copy(); out[:]=[r.iloc[i]-rb2.get(pd.Timestamp(idx.date()),np.nan) for i,idx in enumerate(r.index)]
    return out.dropna()
ex={t:excess(t) for t in listed.index}
ex_espo={t:excess(t,'ESPO') for t in listed.index if close_et_hm(t)==(16,0)}

def window_returns(r, T, Tprev):
    """r: series of daily log (excess) returns indexed by close time ET."""
    out={}
    if Tprev is not None:
        out['coinc_span']=r[(r.index>Tprev)&(r.index<=T)].sum() if ((r.index>Tprev)&(r.index<=T)).any() else np.nan  # NaN = no session in span
    last=r[r.index<=T]
    out['coinc_1d']=last.iloc[-1] if len(last) and last.index[-1]>T-pd.Timedelta(hours=24) else np.nan
    after=r[r.index>T]
    for k in (1,2,3): out[f'lead{k}']=after.iloc[k-1] if len(after)>=k else np.nan
    out['lead_cum3']=after.iloc[:3].sum() if len(after)>=3 else np.nan
    out['lead1_session']=str(after.index[0]) if len(after) else None
    return out

recs=[]
for _,row in tk.iterrows():
    t=row.ticker; T=meta[row.date]; Tp=meta[row.prev_date] if isinstance(row.prev_date,str) else None
    rec=dict(ticker=t,date=row.date)
    for k,v in window_returns(logret[t],T,Tp).items(): rec['ret_'+k]=v
    for k,v in window_returns(ex[t],T,Tp).items(): rec['exret_'+k]=v
    rec['lead1_session_close_et']=rec.pop('exret_lead1_session'); rec.pop('ret_lead1_session',None)
    if t in ex_espo:
        for k,v in window_returns(ex_espo[t],T,Tp).items():
            if not k.endswith('session'): rec['exESPO_'+k]=v
    recs.append(rec)
merged=tk.merge(pd.DataFrame(recs),on=['ticker','date'])
merged.insert(1,'owner',merged.ticker.map(listed.ultimate_owner)); merged.insert(2,'benchmark',merged.ticker.map(listed.local_benchmark))
merged['scrape_time_et']=merged.date.map(lambda d: str(meta[d]))

# YouTube aggregates per ticker per day (all days; YT is fresh daily)
yt=snap[(snap.ticker!='')&snap.yt_units.notna()].groupby(['ticker','date']).agg(yt_units=('yt_units','sum'),yt_score=('yt_score','sum'),yt_new=('yt_new','sum'),yt_games=('yt_units','count')).reset_index()
merged=merged.merge(yt,on=['ticker','date'],how='left')
# flag rows whose lead session is shared with a later fresh obs (weekends/holidays e.g. Chuseok); keep the most recent obs for lead tests
merged['lead_unique']=~merged.duplicated(subset=['ticker','lead1_session_close_et'],keep='last')
merged.to_csv(f'{A}/merged_dataset.csv',index=False)

# also per-game fresh panel
gp=fs[['date','game_key','game','ticker','status','hours','share','yt_score','yt_new','yt_units']].sort_values(['game_key','date'])
gp.to_csv(f'{A}/game_level_fresh_panel.csv',index=False)

# ---------------- (a) lead-lag ----------------
PURE=['TTWO','RBLX','036570.KS','259960.KS','CDR.WA','REMEDY.HE','EVPL.L','263750.KQ','TBLD.L','9697.T','3659.T','UBI.PA','NTES','9766.T','7832.T','9684.T','PDX.ST','COFFEE-B.ST']  # prespecified "games pure-play" set
def perm_p(df,x,y,n=5000):
    d=df[[x,y,'date']].dropna()
    if len(d)<6: return np.nan,np.nan,len(d),np.nan
    rho,p=stats.spearmanr(d[x],d[y])
    # date-block permutation: shuffle which date's Twitch signal pairs with which date's returns (same mapping for all tickers)
    ud=sorted(d.date.unique()); piv=d.pivot_table(index='date',columns=d.index.map(lambda i: merged.loc[i,'ticker']),values=[x,y])
    X=piv[x]; Y=piv[y]; cnt=0; tot_=0
    for _ in range(n):
        perm=rng.permutation(len(ud)); Xp=X.values[perm]
        m=~np.isnan(Xp)&~np.isnan(Y.values)
        if m.sum()<6: continue
        r_=stats.spearmanr(Xp[m],Y.values[m])[0]; tot_+=1; cnt+= abs(r_)>=abs(rho)
    return rho,p,len(d),(cnt+1)/(tot_+1)
def dm(df,c):  # cross-sectional demean by date
    return df[c]-df.groupby('date')[c].transform('mean')
lag_cols=['exret_coinc_span','exret_coinc_1d','exret_lead1','exret_lead2','exret_lead3','exret_lead_cum3']
res=[]
for sig in ['dlog_share','dlog_hours']:
    for subset_name,sub in [('all listed',merged),('pure-play subset',merged[merged.ticker.isin(PURE)])]:
        sub=sub.copy(); sub=sub[sub.hours>0]
        for yc in lag_cols+['ret_coinc_span','ret_lead1']:
            use=sub[sub.lead_unique] if 'lead' in yc else sub
            rho,p,n,pp=perm_p(use,sig,yc,2000)
            res.append(dict(signal=sig,subset=subset_name,target=yc,spearman_rho=rho,p_naive=p,p_date_perm=pp,n=n))
leadlag=pd.DataFrame(res); leadlag.to_csv(f'{A}/leadlag_pooled.csv',index=False)
print(leadlag[leadlag.signal=='dlog_share'].round(3).to_string())

# per ticker
pt=[]
for t,g in merged[merged.hours>0].groupby('ticker'):
    for yc in ['exret_coinc_span','exret_lead1','exret_lead_cum3']:
        gg=g[g.lead_unique] if 'lead' in yc else g
        d=gg[['dlog_share',yc]].dropna()
        if len(d)>=6:
            rho,p=stats.spearmanr(d.dlog_share,d[yc]); r,pr=stats.pearsonr(d.dlog_share,d[yc])
            pt.append(dict(ticker=t,owner=listed.loc[t,'ultimate_owner'],target=yc,n=len(d),spearman=rho,p_spearman=p,pearson=r,p_pearson=pr))
pt=pd.DataFrame(pt)
from statsmodels.stats.multitest import multipletests
pt['q_BH']=np.nan
for yc,g in pt.groupby('target'):
    pt.loc[g.index,'q_BH']=multipletests(g.p_spearman.fillna(1),method='fdr_bh')[1]
pt.sort_values(['target','p_spearman']).to_csv(f'{A}/leadlag_per_ticker.csv',index=False)
print(pt.sort_values('p_spearman').head(12).round(3).to_string())

# ---------------- (b) event study ----------------
EVENTS=[ # name, ticker, launch/start date (local calendar), game_key, note
 ("Marvel's Wolverine launch",'6758.T','2026-09-15',"marvel's wolverine",'PS5 exclusive; Sony huge -> immaterial'),
 ('Fire Emblem: Fortune\'s Weave launch','7974.T','2026-09-17',"fire emblem: fortune's weave",''),
 ('WARDOGS Early Access (pre-sample)','EVPL.L','2026-09-10','wardogs','Twitch not observed at launch; Everplay H1 results 2026-09-15 (confounder)'),
 ('Graveyard Keeper II launch','TBLD.L','2026-09-22','graveyard keeper ii',''),
 ('SILENT HILL: Townfall early access','9766.T','2026-09-22','silent hill: townfall','full launch 09-24; Tokyo closed 09-21..23'),
 ('CONTROL Resonant early access','REMEDY.HE','2026-09-22','control resonant','full launch 09-24'),
 ('CONTROL Resonant full launch','REMEDY.HE','2026-09-24','control resonant',''),
 ('Witcher 3 Remastered launch','CDR.WA','2026-09-29','the witcher 3: wild hunt remastered','free upgrade'),
 ('Transport Fever 3 launch','PDX.ST','2026-09-29','transport fever 3',''),
 ('Minecraft Dungeons II launch','MSFT','2026-09-29','minecraft dungeons ii','immaterial to MSFT (control)'),
 ('ACE COMBAT 8 early access','7832.T','2026-09-29','ace combat 8: wings of theve','full launch 10-02'),
 ('AION 2 global early access','036570.KS','2026-09-30','aion 2','global launch 10-05'),
 ('Gears of War: E-Day early access','MSFT','2026-10-01','gears of war: e-day','immaterial to MSFT; full launch 10-06'),
]
# estimation-window vol: Jul 1 - Aug 31 excess returns
evrows=[]; evpaths={}
for name,t,d0,gk,note in EVENTS:
    r=ex[t].copy(); r.index=[pd.Timestamp(i.date()) for i in r.index]
    est=r[(r.index>='2026-07-01')&(r.index<='2026-08-31')]; sd=est.std()
    after=r[r.index>=pd.Timestamp(d0)]
    if not len(after): continue
    t0=after.index[0]; pos=r.index.get_loc(t0)
    rel={k:(r.iloc[pos+k] if 0<=pos+k<len(r) else np.nan) for k in range(-5,6)}
    def car(a,b):
        v=[rel[k] for k in range(a,b+1)]; 
        if any(pd.isna(x) for x in v): v=[x for x in v if not pd.isna(x)]
        if not v: return np.nan,np.nan,0
        c=sum(v); return c, c/(sd*math.sqrt(len(v))), len(v)
    g=gp[gp.game_key==gk].set_index('date').hours
    pre=g[g.index<d0]; post=g[g.index>=d0]
    row=dict(event=name,ticker=t,owner=listed.loc[t,'ultimate_owner'],start_date=d0,t0_session=str(t0.date()),
             peak_twitch_hours=int(g.max()) if len(g) else None, peak_date=g.idxmax() if len(g) else None, est_sd_daily=sd, note=note)
    for a,b,lab in [(-5,-1,'CAR[-5,-1]'),(0,0,'AR[0]'),(0,1,'CAR[0,+1]'),(1,3,'CAR[+1,+3]'),(0,5,'CAR[0,+5]')]:
        c,z,nn=car(a,b); row[lab]=c; row[lab+'_z']=z; row[lab+'_ndays']=nn
    evrows.append(row); evpaths[name]=rel
ev=pd.DataFrame(evrows); ev.to_csv(f'{A}/event_study.csv',index=False)
print(ev[['event','ticker','t0_session','peak_twitch_hours','CAR[-5,-1]','CAR[-5,-1]_z','AR[0]','AR[0]_z','CAR[0,+1]','CAR[0,+5]','CAR[0,+5]_z','CAR[0,+5]_ndays']].round(4).to_string())

# systematic spike scan (fresh obs, listed games, >=150k hours and >=+100% vs prev fresh obs or new entry >=300k)
sp=[]
for gk,g in gp.groupby('game_key'):
    g=g.set_index('date').reindex(fresh)
    for i in range(1,len(fresh)):
        h1=g.hours.iloc[i]; h0=g.hours.iloc[i-1]
        if pd.isna(h1) or h1<150000: continue
        if (pd.isna(h0) and h1>=300000) or (not pd.isna(h0) and h1/h0>=2):
            sp.append(dict(date=fresh[i],game_key=gk,ticker=gmap.set_index('game_key').loc[gk,'ticker'],status=gmap.set_index('game_key').loc[gk,'status'],hours=h1,prev=h0,ratio=None if pd.isna(h0) else h1/h0))
spikes=pd.DataFrame(sp).sort_values('date'); spikes.to_csv(f'{A}/twitch_spikes.csv',index=False)
print(spikes.to_string())

# ---------------- (c) YouTube ----------------
# per game daily panel, YT robust transforms; within-game demeaned log
yg=snap[snap.yt_units.notna()].copy()
yg['l_units']=np.log1p(yg.yt_units); yg['l_score']=np.log1p(yg.yt_score)
yg['l_units_dm']=yg.l_units-yg.groupby('game_key').l_units.transform('mean')
yg['l_score_dm']=yg.l_score-yg.groupby('game_key').l_score.transform('mean')
yg['new_dm']=yg.yt_new-yg.groupby('game_key').yt_new.transform('mean')
# ARTIFACT GUARD: youtube_collect counts every video as 'new' (absolute views) when the game was not scored the previous day,
# so a game newly entering the YT top-50 (often *because* its Twitch hours spiked) gets an inflated score. Keep only game-days
# whose game was also scored on the previous snapshot date.
prevday={d:dates[i-1] for i,d in enumerate(dates) if i>0}
have=set(zip(yg.game_key,yg.date))
yg['yt_continuous']=[(g,prevday.get(d)) in have for g,d in zip(yg.game_key,yg.date)]
yg_all=yg.copy(); yg=yg[yg.yt_continuous].copy()
yg['l_units_dm']=yg.l_units-yg.groupby('game_key').l_units.transform('mean')
yg['l_score_dm']=yg.l_score-yg.groupby('game_key').l_score.transform('mean')
yg['new_dm']=yg.yt_new-yg.groupby('game_key').yt_new.transform('mean')
# game-level fresh twitch change
gfr=gp.copy(); gfr['lh']=np.log(gfr.hours.where(gfr.hours>0))
gfr=gfr.set_index(['game_key','date']).lh.unstack().reindex(columns=fresh)
yres=[]
for i in range(1,len(fresh)):
    d1,d0=fresh[i],fresh[i-1]
    dl=(gfr[d1]-gfr[d0]).dropna()
    days_between=[d for d in dates if d0<=d<d1]   # YT observed before the window closes (lead)
    for lab,cols_days in [('yt_lead (days in [prev_fresh, fresh))',days_between),('yt_same_day (fresh day)',[d1])]:
        y=yg[yg.date.isin(cols_days)].groupby('game_key')[['l_units_dm','l_score_dm','new_dm']].mean()
        j=y.join(dl.rename('dlog_twitch'),how='inner')
        for _,rr in j.iterrows(): yres.append(dict(pair=lab,date=d1,game_key=rr.name,**rr.to_dict()))
yr=pd.DataFrame(yres)
yc_rows=[]
for lab,g in yr.groupby('pair'):
    for xcol in ['l_units_dm','l_score_dm','new_dm']:
        g2=g.copy(); g2['x']=g2[xcol]-g2.groupby('date')[xcol].transform('mean'); g2['y']=g2.dlog_twitch-g2.groupby('date').dlog_twitch.transform('mean')
        rho,p=stats.spearmanr(g2.x,g2.y,nan_policy='omit')
        # cluster-robust check: per-date correlations then t-test across dates
        per=[stats.spearmanr(h.x,h.y)[0] for _,h in g2.groupby('date') if len(h)>=8]
        tt=stats.ttest_1samp(per,0) if len(per)>=3 else (np.nan,np.nan)
        yc_rows.append(dict(test='YouTube -> Twitch (game level)',timing=lab,x=xcol,y='dlog_twitch (date-demeaned)',spearman=rho,p_naive=p,n=len(g2),mean_per_date_rho=np.mean(per),p_across_dates=tt[1],n_dates=len(per)))
# YouTube -> stock (ticker daily). YT measured at scrape on day D (~9:45 ET) vs next closes after scrape
# matched-game ticker change: sum of units over games scored on both D-1 and D (continuous), log change
gu=yg_all.pivot_table(index='game_key',columns='date',values='yt_units')
tick_of=gmap.set_index('game_key').ticker
ytk_rows=[]
for i in range(1,len(dates)):
    d1,d0=dates[i],dates[i-1]
    if d0 not in gu.columns or d1 not in gu.columns: continue
    both=gu[[d0,d1]].dropna()
    both=both[both.index.map(lambda g: tick_of.get(g,'')!='')]
    for t,g in both.groupby(both.index.map(lambda g: tick_of[g])):
        ytk_rows.append(dict(ticker=t,date=d1,d_l_units=np.log1p(g[d1].sum())-np.log1p(g[d0].sum()),n_games=len(g)))
ytk=pd.DataFrame(ytk_rows)
sr=[]
for _,rr in ytk.iterrows():
    t=rr.ticker; T=meta[rr.date]
    w=window_returns(ex[t],T,None); sr.append(dict(ticker=t,date=rr.date,d_l_units=rr.d_l_units,ex_lead1=w['lead1'],ex_coinc=w['coinc_1d'],ex_cum3=w['lead_cum3']))
sr=pd.DataFrame(sr).dropna(subset=['d_l_units'])
sr=sr.drop_duplicates(subset=['ticker','ex_lead1'])   # weekend scrapes map to same next session; keep first
for ycol in ['ex_coinc','ex_lead1','ex_cum3']:
    d=sr[['d_l_units',ycol,'date']].dropna()
    rho,p=stats.spearmanr(d.d_l_units,d[ycol])
    per=[stats.spearmanr(h.d_l_units,h[ycol])[0] for _,h in d.groupby('date') if len(h)>=6]
    tt=stats.ttest_1samp([x for x in per if not np.isnan(x)],0)
    yc_rows.append(dict(test='YouTube -> stock (ticker daily)',timing='YT change at scrape D',x='d log(YT view units)',y=ycol,spearman=rho,p_naive=p,n=len(d),mean_per_date_rho=np.nanmean(per),p_across_dates=tt[1],n_dates=len(per)))
# diagnostic: same-day test WITHOUT the continuity guard, to show the artifact
yres2=[]
yga=yg_all.copy(); yga['l_units_dm']=yga.l_units-yga.groupby('game_key').l_units.transform('mean')
for i in range(1,len(fresh)):
    d1,d0=fresh[i],fresh[i-1]; dl=(gfr[d1]-gfr[d0]).dropna()
    y=yga[yga.date==d1].set_index('game_key')[['l_units_dm']].join(dl.rename('dlog_twitch'),how='inner'); y['date']=d1; yres2.append(y)
y2=pd.concat(yres2); y2['x']=y2.l_units_dm-y2.groupby('date').l_units_dm.transform('mean'); y2['y']=y2.dlog_twitch-y2.groupby('date').dlog_twitch.transform('mean')
rho,p=stats.spearmanr(y2.x,y2.y)
yc_rows.append(dict(test='YouTube -> Twitch (game level) [NO continuity guard, artifact-prone]',timing='yt_same_day (fresh day)',x='l_units_dm',y='dlog_twitch (date-demeaned)',spearman=rho,p_naive=p,n=len(y2)))
ytres=pd.DataFrame(yc_rows); ytres.to_csv(f'{A}/youtube_tests.csv',index=False); print(ytres.round(3).to_string())
# YT ahead of launches: AION2/SH/Control/Witcher units by day
yt_launch=snap[snap.game_key.isin(['aion 2','silent hill: townfall','control resonant','the witcher 3: wild hunt remastered','gears of war: e-day','minecraft dungeons ii'])][['date','game_key','hours','yt_new','yt_units','yt_score']]
yt_launch.sort_values(['game_key','date']).to_csv(f'{A}/launch_titles_daily.csv',index=False)

# ---------------- (d) share trends vs stock trend ----------------
first,last=fresh[0],fresh[-1]
trend=[]
for t,g in merged.groupby('ticker'):
    g=g.sort_values('date'); s=g.share.values
    x=np.arange(len(s)); m=s>0
    slope=np.polyfit(x[m],np.log(s[m]),1)[0] if m.sum()>=6 else np.nan
    r=ex[t]; cum=r[(r.index>meta[first])&(r.index<=meta[last])].sum()
    rr=logret[t]; cumraw=rr[(rr.index>meta[first])&(rr.index<=meta[last])].sum()
    trend.append(dict(ticker=t,owner=listed.loc[t,'ultimate_owner'],obs_with_hours=int(m.sum()),share_first=s[0],share_last=s[-1],mean_share=s.mean(),
        log_share_slope_per_obs=slope,cum_excess_return=cum,cum_raw_return=cumraw))
tr=pd.DataFrame(trend).sort_values('mean_share',ascending=False); tr.to_csv(f'{A}/share_trend_vs_stock.csv',index=False)
d=tr.dropna(subset=['log_share_slope_per_obs'])
rho,p=stats.spearmanr(d.log_share_slope_per_obs,d.cum_excess_return)
print('share trend vs cum excess: rho',rho,'p',p,'n',len(d)); print(tr.round(4).to_string())
summary=dict(fresh_days=fresh, n_fresh=len(fresh), share_trend_rho=rho, share_trend_p=p, share_trend_n=len(d))
json.dump(summary,open(f'{A}/_summary.json','w'),indent=1,default=str)
pd.to_pickle(dict(evpaths=evpaths,ex=ex,logret=logret,meta=meta,fresh=fresh,tot=tot),f'{A}/_cache.pkl')
