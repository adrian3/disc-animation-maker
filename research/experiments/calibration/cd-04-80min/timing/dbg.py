import sys; HD=sys.argv[2:]; sys.argv=[sys.argv[0], sys.argv[1]]+HD
exec(open('sim_cd_test.py').read().split("dev = SimCD")[0])
from discprobe import analysis
dev = SimCD(mode="cav", seed=3)
lad = Ladder(dev, r0_mm=24.68, pitch_um=1.47, bit_nm=277.6621, reps=24, speed_kbs=None, log=print, host_delay_ms=float(sys.argv[2]) if len(sys.argv)>2 else 25.0)
tp=lad.tp; tp.setup(); lad.sector_bits, lad.blk = 57624, 1; tp.cache_test()
lad.ranges=[(10769,305149)]; lad.ref=157959; lad.n_ref=lad._n_end(lad.ref); lad.settle()
ref_t,x_t,durs=[],[],[]
for _ in range(24):
    r=tp._measure(lad.ref,"ref"); durs.append(r.duration_us)
    if tp._usable(r): ref_t.append(r.t_end_ns)
    x=tp._measure(157984,"target")
    if tp._usable(x): x_t.append(x.t_end_ns)
print(len(ref_t),len(x_t), sorted(durs)[:5])
fit=lad._ref_period(ref_t); print(fit.summary() if fit else None, lad.T)
ph=analysis.robust_circular_mean(analysis.phase_offsets(fit,x_t)); print(ph)
