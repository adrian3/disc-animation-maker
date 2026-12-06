"""Disc 4 (2026-11-09): same overlay as disc 3, on a coarse target generated from the
repo's measured verbatim-azo-43438 80-minute preset (24.837775-58.020875 mm, 359,848 sectors).

Add black spoke segments only in protected white gaps of an existing calibration track.

Logical-byte/file-byte mapping follows CddaInterleaveTable.cs and the WAV byte swap
from CdAudioByteOrder.cs. Existing calibration-band payload is preserved exactly.
This is a custom diagnostic overlay, not a new official calibration-target schema.
"""
from pathlib import Path
import json,math,shutil,hashlib,wave
import numpy as np

out=Path(__file__).resolve().parent
base=out/'base'
metadata=json.loads((base/'manifest.json').read_text())
p=metadata['parameters']; r0=p['InnerRadiusMm'];r1=p['OuterRadiusMm'];total=p['Sectors']*2352
trackbytes=p['UsableSectors']*2352
wave_out=out/'cd-80min.wav'
if wave_out.exists():raise RuntimeError('Refusing to overwrite an existing review track')
shutil.copyfile(base/'cd-coarse.wav',wave_out)
# Leave 1.1 mm of unmodified white outside every protected band edge.
# The stock reader searches +/-0.70 mm and samples +/-0.13 mm around edges.
guard=1.1
bands=metadata['bandEdges']
gaps=[(bands[i]['predictedOuterRadiusMm']+guard,bands[i+1]['predictedInnerRadiusMm']-guard) for i in range(2)]
# Reproduce the repository's 24-lane inverse delay offsets.
k_even=[0,8,16,2,10,18];k_odd=[4,12,20,6,14,22]
offsets=[]
for i in range(24):
 if i<12:
  odd=i&1;delay=odd-24*(i*4+(2 if odd else 3))+k_even[i//2]
 else:
  odd=(i-12)&1;delay=odd-24*((i+4)*4+(0 if odd else 1))+k_odd[(i-12)//2]
 col=delay%24;frame=(col-delay)//24
 offsets.append(24*111-24*frame+col-i)
offsets=np.array(offsets,dtype=np.int64)
source=np.memmap(base/'cd-coarse.wav',mode='r',dtype=np.uint8,offset=44,shape=(trackbytes,))
dest=np.memmap(wave_out,mode='r+',dtype=np.uint8,offset=44,shape=(trackbytes,))
length=p['Sectors']/75*p['LinearDensity'];span=r1*r1-r0*r0
half_angle=math.radians(10) # Four 20-degree-wide black spoke segments per white annulus.
modified=0
logical_ranges=[]
for lo,hi in gaps:
 first=math.ceil((lo*lo-r0*r0)/span*total)
 end=math.floor((hi*hi-r0*r0)/span*total)+1
 logical_ranges.append([first,end])
 for start in range(first,end,1048576):
  logical=np.arange(start,min(start+1048576,end),dtype=np.int64)
  radius=np.sqrt(r0*r0+logical/total*span)
  theta=2*length*(radius-r0)/span
  spoke=np.abs((theta+math.pi/4)%(math.pi/2)-math.pi/4)<=half_angle
  logical=logical[spoke]
  # The generator's native order is big-endian; WAV swaps each adjacent pair.
  fileidx=(logical+offsets[logical%24])^1
  assert np.all(fileidx<trackbytes)
  assert np.all(source[fileidx]==0xAA), 'Overlay touched non-white baseline payload'
  dest[fileidx]=0x0D
  modified+=len(fileidx)
dest.flush()
# Check every changed byte, in inverse address order, against the guard and spoke mask.
inverse=np.full(24,-1,np.int64)
for i,offset in enumerate(offsets):
 column=(i+int(offset))%24
 assert inverse[column]==-1
 inverse[column]=i
assert np.all(inverse>=0)
changes=0
for first in range(0,trackbytes,1048576):
 last=min(trackbytes,first+1048576)
 diff=np.flatnonzero(source[first:last]!=dest[first:last])+first
 if len(diff)==0:continue
 assert np.all(source[diff]==0xAA) and np.all(dest[diff]==0x0D)
 native=diff^1
 lane=inverse[native%24]
 logical=native-offsets[lane]
 radius=np.sqrt(r0*r0+logical/total*span)
 permitted=np.zeros(len(radius),dtype=bool)
 for lo,hi in gaps:permitted|=(radius>=lo)&(radius<=hi)
 assert np.all(permitted), 'A calibration band or guard was changed'
 theta=2*length*(radius-r0)/span
 assert np.all(np.abs((theta+math.pi/4)%(math.pi/2)-math.pi/4)<=half_angle+1e-9)
 changes+=len(diff)
assert changes==modified
with wave.open(str(wave_out),'rb') as w:
 assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes())==(2,2,44100,p['UsableSectors']*588)
(out/'cd-80min.cue').write_text('FILE "cd-80min.wav" WAVE\n  TRACK 01 AUDIO\n    INDEX 01 00:00:00\n')
# Keep the original official target separate from the custom overlay specification.
shutil.copyfile(base/'cd-coarse.calibration.json',out/'base-coarse.calibration.json')
manifest={
 'status':'Prepared; 80-min Verbatim AZO 43438 preset geometry; burn pending',
 'type':'Custom hybrid: official coarse target plus diagnostic spokes in white gaps',
 'baseTargetId':metadata['targetId'],'baseWavSha256':hashlib.file_digest((base/'cd-coarse.wav').open('rb'),'sha256').hexdigest(),
 'parameters':p,'spokes':{'count':4,'centerAnglesDegrees':[0,90,180,270],'angularWidthDegrees':20,
 'radialSegmentsMm':gaps,'guardFromCalibrationEdgesMm':guard},
 'payloadBytesChanged':modified,'validation':{'allModifiedBytesVerified':True,
 'everyCalibrationBandAndGuardUnchanged':True,'changesOnly':'AA to 0D inside the specified spoke mask',
 'waveFormatAndLengthPassed':True},
 'wavSha256':hashlib.file_digest(wave_out.open('rb'),'sha256').hexdigest(),
 'note':'The copied base target record describes the protected calibration portion only. Retain this custom-overlay manifest with it. Spokes are visual diagnostics, not additional stock-reader fitting marks.'}
(out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'spokeSegmentsMm':gaps,'payloadBytesChanged':modified,'verified':True,'sha256':manifest['wavSha256']},indent=2))
