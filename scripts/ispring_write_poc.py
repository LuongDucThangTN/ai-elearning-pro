import zipfile, re, uuid, shutil, os, sys
SRC_PPTX = sys.argv[1]; SRC_PROJ = sys.argv[2]; OUT = sys.argv[3]
NAME = "1. LESSON-1-THE-ENVIRONMENT - AUTO_TEST"
BASE = "J:\\Elearning 2026\\Nguyễn Thảo Vân\\PPT TA2 THAO VAN\\"
PPTX_PATH = BASE + NAME + ".pptx"; RES = BASE + NAME + "\\"
new_uuid = "{" + str(uuid.uuid4()).upper() + "}"
A_RES, A_FILE = "a17e0004", "a17f0004.wav"
V_RES, V_FILE = "b17e0005", "b17f0005.mp4"
A_DUR, V_DUR = 23897, 34968
TITLES = {5: "AUTO_04 Tiêu đề tự động – Môi trường", 6: "AUTO_05 Tiêu đề tự động – Video"}  # tagN -> title
def esc(s): return s.replace("&","&amp;").replace("<","&lt;").replace(">","&gt;").replace('"',"&quot;").replace("\n","&#xA;")
def setval(xml, name, val):
    new = f'<p:tag name="{name}" val="{esc(val)}"/>'
    pat = re.compile(r'<p:tag name="%s" val="[^"]*"/>' % re.escape(name))
    if pat.search(xml): return pat.sub(lambda m: new, xml, count=1)
    return xml.replace('</p:tagLst>', new + '</p:tagLst>')
def getval(xml, name):
    return re.search(r'<p:tag name="%s" val="([^"]*)"/>' % re.escape(name), xml).group(1)
zin = zipfile.ZipFile(SRC_PPTX)
files = {i.filename: zin.read(i.filename) for i in zin.infolist()}
order = [i.filename for i in zin.infolist()]
t = {n: files[f"ppt/tags/tag{n}.xml"].decode("utf8") for n in (1,5,6)}
sid4 = re.search(r'ISPRING_SLIDE_ID_2" val="([^"]+)"', t[5]).group(1)
sid5 = re.search(r'ISPRING_SLIDE_ID_2" val="([^"]+)"', t[6]).group(1)
# tag1: paths + uuid + narration tracks
x = t[1]
for k, v in [("ISPRING_RESOURCE_FOLDER", RES), ("ISPRING_SCREEN_RECS_UPDATED", RES), ("ISPRING_PRESENTATION_PATH", PPTX_PATH),
             ("ISPRING_UUID", new_uuid), ("ISPRING_PRESENTATION_COURSE_TITLE", NAME), ("ISPRING_PRESENTATION_TITLE", NAME)]:
    x = setval(x, k, v)
atrack = (f'      <audioTrack duration="{A_DUR}" muted="false" name="AUTO_audio_slide04" resource="{A_RES}" slideId="{sid4}" startTime="0" stepIndex="0" volume="1">\n'
          f'        <audio channels="2" format="s16" sampleRate="24000"/>\n      </audioTrack>\n')
vtrack = (f'      <videoTrack duration="{V_DUR}" muted="false" name="AUTO_video_slide05" resource="{V_RES}" slideId="{sid5}" startTime="0" stepIndex="0" volume="1">\n'
          f'        <video format="yuv420p" frameRate="29.97002997003" height="1080" pixelAspectRatio="1" width="1920"/>\n'
          f'        <audio channels="2" format="fltp" sampleRate="48000"/>\n      </videoTrack>\n')
ae, ve = esc("    </audioTracks>"), esc("    </videoTracks>")
assert x.count(ae) == 1 and x.count(ve) == 1
x = x.replace(ae, esc(atrack) + ae).replace(ve, esc(vtrack) + ve)
files["ppt/tags/tag1.xml"] = x.encode("utf8")
# slide tags + transitions
for n, slide, dur in ((5, 4, A_DUR), (6, 5, V_DUR)):
    y = setval(t[n], "GENSWF_SLIDE_TITLE", TITLES[n])
    y = setval(y, "GENSWF_ADVANCE_TIME", f"{dur/1000:.3f}")
    files[f"ppt/tags/tag{n}.xml"] = y.encode("utf8")
    s = files[f"ppt/slides/slide{slide}.xml"].decode("utf8")
    assert s.count('advTm="1"') == 2
    files[f"ppt/slides/slide{slide}.xml"] = s.replace('advTm="1"', f'advTm="{dur}"').encode("utf8")
os.makedirs(OUT, exist_ok=True)
with zipfile.ZipFile(os.path.join(OUT, NAME + ".pptx"), "w", zipfile.ZIP_DEFLATED) as z:
    for f in order: z.writestr(f, files[f])
# project folder
P = os.path.join(OUT, NAME); shutil.copytree(SRC_PROJ, P)
open(os.path.join(P, "uuid"), "w", newline="").write(new_uuid)
clip = lambda fn, d: ('<?xml version="1.0" encoding="UTF-8" standalone="no" ?>\n<mediaClip denoised="false" endTrimDuration="0" startTrimDuration="0" version="1">\n\n'
    f'  <files>\n    <file id="1" path="..\\files\\{fn}"/>\n  </files>\n\n  <dataChunks>\n    <fileChunk fileId="1">\n      <range duration="{d}" startTime="0"/>\n'
    '    </fileChunk>\n  </dataChunks>\n\n</mediaClip>\n')
for kind, res, fn, src, d in (("audio2", A_RES, A_FILE, "5e798511.wav", A_DUR), ("video2", V_RES, V_FILE, "03ec4fc2.mp4", V_DUR)):
    os.makedirs(os.path.join(P, kind, res))
    open(os.path.join(P, kind, res, "info.xml"), "w").write(clip(fn, d))
    shutil.copy(os.path.join(P, kind, "files", src), os.path.join(P, kind, "files", fn))
p2 = ('<?xml version="1.0"?>\n<presentations>\n\t<presentation src="' + PPTX_PATH + '">\n'
      '\t\t<resource src="audio2\\50995eea"/>\n\t\t<resource src="video2\\a47b11f4"/>\n'
      f'\t\t<resource src="audio2\\{A_RES}"/>\n\t\t<resource src="video2\\{V_RES}"/>\n\t</presentation>\n</presentations>\n')
open(os.path.join(P, "presentations2.xml"), "w").write(p2)
print("ok", new_uuid, sid4, sid5)
