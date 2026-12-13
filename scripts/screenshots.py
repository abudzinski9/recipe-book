import sys, functools, http.server, threading, os
from playwright.sync_api import sync_playwright
ROOT=sys.argv[1]; base=sys.argv[2]; out=sys.argv[3]
srv=None
if base=="local":
    h=functools.partial(type("Q",(http.server.SimpleHTTPRequestHandler,),{"log_message":lambda *a:None}),directory=ROOT+"/site")
    srv=http.server.ThreadingHTTPServer(("127.0.0.1",0),h); threading.Thread(target=srv.serve_forever,daemon=True).start()
    base="http://127.0.0.1:%d/"%srv.server_address[1]
with sync_playwright() as p:
    b=p.chromium.launch(channel="chrome")
    for name,vp,mob,hash_ in [("390x844",(390,844),True,"#classic-lime-margarita/pitcher"),("1280x900",(1280,900),False,"#clubhouse-pasta/900-g-flour-batch")]:
        c=b.new_context(viewport={"width":vp[0],"height":vp[1]},device_scale_factor=2 if mob else 1,is_mobile=mob,has_touch=mob)
        pg=c.new_page(); pg.goto(base+hash_); pg.reload(); pg.wait_for_selector("article.card"); pg.wait_for_timeout(300)
        pg.screenshot(path=out+"/recipe-"+name+".png")
        pg.goto(base); pg.reload(); pg.wait_for_selector(".list a"); pg.wait_for_timeout(300)
        pg.screenshot(path=out+"/list-"+name+".png")
    b.close()
