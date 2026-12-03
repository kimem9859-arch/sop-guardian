import numpy as np
P=1000/25.8
rng=np.random.default_rng(1)
def sim(m,cv,N=20000):
    sh=1/cv**2; sc=m/sh
    free=2; queue=[]  # queue holds completion times (frames ready)
    capturing=None    # end time of current capture
    send_end=None; sent=0; lat=[]
    t=0.0; k=0
    events=[]
    # discrete loop over vsyncs, handling send completions in between
    send_q_frame=None
    for k in range(N):
        v=k*P
        # process send completions before v
        while True:
            # start send if idle and queue
            if send_end is None and queue:
                st=max(queue[0][0], 0); 
                fr=queue.pop(0)
                start=max(fr[0], last_end if 'last_end' in dir() else 0)
            break
        pass
    return None
# simpler event-driven simulation
def sim2(m,cv,T=600000.0):
    sh=1/cv**2; sc=m/sh
    free=2; ready=[]; sending_until=None; sent=0; lat=[]
    cap_end=None; cap_start=None
    t=0.0; k=0
    next_v=0.0
    cur_send=None
    while t<T:
        # next event: vsync, capture end, send end
        cands=[next_v]
        if cap_end is not None: cands.append(cap_end)
        if sending_until is not None: cands.append(sending_until)
        t=min(cands)
        if sending_until is not None and t==sending_until:
            free+=1; sent+=1; lat.append(t-cur_send); sending_until=None
        if cap_end is not None and t==cap_end:
            ready.append(cap_start); cap_end=None
        if t==next_v:
            if cap_end is None and free>0:
                free-=1; cap_start=t; cap_end=t+P
            next_v+=P
        if sending_until is None and ready:
            cur_send=ready.pop(0)
            sending_until=t+rng.gamma(sh,sc)
    return sent/(T/1000), np.median(lat), np.percentile(lat,90)
for cv in (0.35,0.5):
    for m in (20,24,27,30,33,36,40,45,50):
        f,l50,l90=sim2(m,cv)
        print("cv %.2f mean_T %2d ms -> fps %.1f  캡처시작→전송끝 중앙 %.0f ms p90 %.0f"%(cv,m,f,l50,l90))
