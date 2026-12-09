# Pulsebit-EcgFile (SRC-AND: PulsebitBleResponse.java:260ff): 44-B-Header, HR-Serie, int16-LE-Samples
import sys, struct, statistics
d = open(sys.argv[1], 'rb').read()
hrs, wave, hr, st, qrs, pvcs, qtc, result, mm, fm, qt = struct.unpack_from('<HIHhHHHIBBH', d, 0)
print(f"hrsDataSize={hrs} waveDataSize={wave} hr={hr} st={st/100} qrs={qrs} pvcs={pvcs} qtc={qtc} result=0x{result:08x} measureMode={mm} filterMode={fm} qt={qt}")
print(f"44 + {hrs} + {wave} = {44+hrs+wave} vs. Datei {len(d)} → {'passt' if 44+hrs+wave == len(d) else 'PASST NICHT'}")
print("Header 24–43:", d[24:44].hex(' '))
print("HR-Serie:", struct.unpack_from(f'<{hrs//2}H', d, 44))
n = wave // 2; s = struct.unpack_from(f'<{n}h', d, 44 + hrs)
mv = [x * 4033 / 3145632 for x in s]
print(f"{n} Samples → {n/250:.2f} s bei 250 Hz (recordingTime {hrs/2} s); mV min/max {min(mv):.3f}/{max(mv):.3f}")
med = statistics.median(s); thr = med + 0.5 * (max(s) - med)
peaks = []; i = 0
while i < n:
    if s[i] > thr:
        j = max(range(i, min(i + 40, n)), key=lambda k: s[k]); peaks.append(j); i = j + 60
    else: i += 1
rr = [b - a for a, b in zip(peaks, peaks[1:])]
m = statistics.median(rr)
print(f"{len(peaks)} R-Zacken, median RR {m} Samples → {60*250/m:.0f}/min bei 250 Hz ({60*500/m:.0f}/min bei 500 Hz); Header-HR {hr}")
print("RR (ms):", [round(r*4) for r in rr])
open(sys.argv[2], 'w').write("t_s,mV\n" + "".join(f"{k/250:.3f},{v:.4f}\n" for k, v in enumerate(mv)))
