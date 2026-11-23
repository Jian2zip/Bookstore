import sys, json, numpy as np, soundfile as sf
from kokoro_onnx import Kokoro
tts, out = sys.argv[1], sys.argv[2]
k = Kokoro(tts+"/kokoro-v1.0.int8.onnx", tts+"/voices-v1.0.bin")
lines = json.load(open(out+"/script.json"))
sr=24000; pieces=[np.zeros(int(0.6*sr))]; t=0.6; tl=[]
for L in lines:
    s,sr = k.create(L["text"], voice="af_heart", speed=1.0, lang="en-us")
    d=len(s)/sr; tl.append(dict(L, start=round(t,3), end=round(t+d,3))); pieces.append(s); t+=d
    gap=0.45; pieces.append(np.zeros(int(gap*sr))); t+=gap
pieces.append(np.zeros(int(1.2*sr))); t+=1.2
a=np.concatenate(pieces).astype(np.float32); sf.write(out+"/voice.wav", a, sr)
fps=30; n=int(np.ceil(t*fps)); env=[]
for i in range(n):
    seg=a[int(i/fps*sr):int((i+1)/fps*sr)]
    env.append(float(np.sqrt(np.mean(seg**2))) if len(seg) else 0.0)
m=max(env); env=[round(min(1,e/(m*0.6)),3) for e in env]
json.dump({"duration":t,"fps":fps,"lines":tl,"env":env}, open(out+"/timeline.json","w"))
print("total", t); [print(x["scene"],x["start"],x["end"]) for x in tl]
