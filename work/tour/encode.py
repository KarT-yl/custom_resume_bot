import json,wave,math,subprocess as sp,re,concurrent.futures as cf
from pathlib import Path
scenes=json.loads(Path('scenes.json').read_text(encoding='utf8'))
out='../../outputs/Astra Apply Tour'
fps=20
rows=[];frames=[];caps=[];chap=[]
def stamp(t):
 m,s=divmod(round(t*1000),60000)
 return f'00:{m:02}:{s//1000:02},{s%1000:03}'
with wave.open('narration.wav','wb') as dst:
 for i,(ch,step,key,title,sub,script) in enumerate(scenes):
  with wave.open(str(i)+'.wav') as src:
   if not i:dst.setparams(src.getparams())
   hz=src.getframerate()
   assert src.getnchannels()==1 and src.getsampwidth()==2
   start=sum(frames)/fps
   length=src.getnframes()/hz
   frames.append(math.ceil((length+.5)*fps))
   end=sum(frames)/fps
   dst.writeframes(b'\0\0'*round(hz*.15)+src.readframes(src.getnframes()))
   dst.writeframes(b'\0\0'*(round(end*hz)-dst.tell()))
   if ch:chap.append((start,ch))
   rows.append(dict(start=start,end=end,ch=ch,step=step,script=script))
   lines=[]
   for sentence in re.split(r'(?<=[.?!]) ',script):
    words=sentence.split()
    k=math.ceil(len(words)/13)
    for j in range(k): lines.append(' '.join(words[round(len(words)*j/k):round(len(words)*(j+1)/k)]))
   t=start+.15
   for line in lines:
    u=t+length*(len(line)+1)/(len(script)+1)
    caps.append([t,u,line]);t=u
Path('timings.json').write_text(json.dumps([rows,caps]),encoding='utf8')
Path(out+'.srt').write_text(''.join(f'{j+1}\n{stamp(t)} --> {stamp(u)}\n{line}\n\n' for j,(t,u,line) in enumerate(caps)),encoding='utf8')
Path('meta.txt').write_text(';FFMETADATA1\n'+''.join(f'[CHAPTER]\nTIMEBASE=1/1000\nSTART={round(a*1000)}\nEND={round(b*1000)}\ntitle={ch}\n' for (a,ch),(b,_) in zip(chap,chap[1:]+[(end,'')])),encoding='utf8')
def ff(*args):sp.run(['ffmpeg','-v','error','-y',*args],check=True)
Path('parts').mkdir(exist_ok=True)
def render(i):
 n=frames[i]
 flt=''.join(f'[{j}:v]format=yuv444p,setsar=1,loop=loop=-1:size=1:start=0,setpts=N/({fps}*TB)[p{j}];' for j in range(2))+f'[p0][p1]xfade=transition=fade:duration=0.55:offset={n/fps*.42},trim=end_frame={n},fade=in:0:5,fade=out:{n-5}:5,format=yuv420p[v]'
 ff('-filter_complex_threads','1','-framerate',str(fps),'-i',f'slide{i}0.png','-framerate',str(fps),'-i',f'slide{i}1.png','-filter_complex',flt,'-map','[v]','-frames:v',str(n),'-c:v','libx264','-threads','4','-crf','16','-preset','veryfast','-an','-video_track_timescale','24000',f'parts/{i:02}.mp4')
 print(i,flush=True)
with cf.ThreadPoolExecutor(4) as pool:list(pool.map(render,range(len(rows))))
Path('list.txt').write_text(''.join(f"file 'parts/{i:02}.mp4'\n" for i in range(len(rows))))
ff('-f','concat','-safe','0','-i','list.txt','-i','narration.wav','-i',out+'.srt','-f','ffmetadata','-i','meta.txt','-map','0:v','-map','1:a','-map','2:s','-map_metadata','3','-map_chapters','3','-c:v','copy','-c:a','aac','-b:a','112k','-af','highpass=f=65,loudnorm=I=-16:TP=-1.5:LRA=9','-ar','44100','-c:s','mov_text','-metadata:s:s:0','language=eng','-movflags','+faststart',out+'.mp4')
