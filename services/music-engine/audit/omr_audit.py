import json, time, pathlib, traceback, io
from PIL import Image, ImageOps, ImageEnhance, ImageFilter
from app import analyze_score
root=pathlib.Path("/samples")
def run(name, payload):
    start=time.monotonic()
    try:
        r=analyze_score(payload)
        print("OMR_AUDIT",json.dumps({"sample":name,"status":"executed","notes":len(r["notes"]),"measures":r["measureCount"],"parts":r["parts"],"first_notes":r["notes"][:8],"warnings":r["warnings"],"seconds":round(time.monotonic()-start,2)},ensure_ascii=False),flush=True)
    except Exception as e:
        print("OMR_AUDIT",json.dumps({"sample":name,"status":"failed","error":str(getattr(e,"detail",repr(e))),"seconds":round(time.monotonic()-start,2)},ensure_ascii=False),flush=True)
for filename in ("chula.png","allegretto.png","autothreshold_test.JPG"):
    p=root/filename
    if p.exists(): run(filename,p.read_bytes())
p=root/"allegretto.png"
if p.exists():
    with Image.open(p) as original:
        image=ImageOps.grayscale(original).rotate(3,expand=True,fillcolor=230)
        image=ImageEnhance.Contrast(image).enhance(.7).filter(ImageFilter.GaussianBlur(.6))
        buf=io.BytesIO();image.save(buf,format="JPEG",quality=65)
        run("allegretto simulated phone degradation (not actual photo)",buf.getvalue())
