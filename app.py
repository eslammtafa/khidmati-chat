import sqlite3, json, secrets, re
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs
import os

DB = "khidmati.db"

def init():
    con = sqlite3.connect(DB)
    con.execute("CREATE TABLE IF NOT EXISTS rooms (code TEXT PRIMARY KEY)")
    con.execute("CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY AUTOINCREMENT, room TEXT, nick TEXT, text TEXT)")
    con.execute("INSERT OR IGNORE INTO rooms VALUES ('general')")
    con.commit(); con.close()

init()

HTML = """<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Khidmati Chat</title>
<style>body{font-family:Arial;background:#f4f4f4;margin:0}header{background:#0f766e;color:#fff;padding:15px;text-align:center}main{max-width:700px;margin:20px auto;background:#fff;padding:20px;border-radius:12px}#msgs{height:350px;overflow:auto;border:1px solid #ddd;padding:10px}input{padding:10px;width:65%;border:1px solid #ddd;border-radius:8px}button{padding:10px 14px;background:#0f766e;color:#fff;border:0;border-radius:8px}</style>
</head><body><header><h1>Khidmati - Chat</h1></header><main>
<input id="nick" placeholder="Your Name"><br><br>
<button onclick="createRoom()">Create Private Room</button> <input id="joinCode" placeholder="Room Code"> <button onclick="joinRoom()">Join</button>
<p id="roomInfo"></p><h3 id="title">General Chat</h3>
<div id="msgs"></div><br>
<input id="text" placeholder="Write message..."> <button onclick="send()">Send</button>
</main><script>
let room="general", lastId=0;
async function load(){ let r=await fetch(`/api/chat/${room}?after=0`); let d=await r.json(); document.getElementById('msgs').innerHTML=d.map(m=>`<p><b>${m.nick}:</b> ${m.text}</p>`).join(''); lastId=d.length?d[d.length-1].id:0; }
async function poll(){ let r=await fetch(`/api/chat/${room}?after=${lastId}`); let d=await r.json(); d.forEach(m=>{ document.getElementById('msgs').innerHTML+=`<p><b>${m.nick}:</b> ${m.text}</p>`; lastId=m.id; }); }
async function send(){ let nick=document.getElementById('nick').value; let text=document.getElementById('text').value; if(nick.length<2||!text) return alert('Write name and message'); await fetch(`/api/chat/${room}`,{method:'POST',body:JSON.stringify({nick,text})}); document.getElementById('text').value=''; poll(); }
async function createRoom(){ let r=await fetch('/api/rooms',{method:'POST'}); let d=await r.json(); document.getElementById('roomInfo').innerText='Your Code: '+d.code; room=d.code; document.getElementById('title').innerText='Private Room: '+room; load(); }
async function joinRoom(){ room=document.getElementById('joinCode').value.toUpperCase(); document.getElementById('title').innerText='Private Room: '+room; load(); }
load(); setInterval(poll,3000);
</script></body></html>"""

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/":
            self.send_response(200); self.send_header("Content-type","text/html"); self.end_headers(); self.wfile.write(HTML.encode()); return
        if u.path.startswith("/api/chat/"):
            room = u.path.split("/")[-1].upper() if u.path.split("/")[-1] != "general" else "general"
            after = int(parse_qs(u.query).get("after",["0"])[0])
            con = sqlite3.connect(DB); con.row_factory = sqlite3.Row
            rows = con.execute("SELECT id,nick,text FROM messages WHERE room=? AND id>? ORDER BY id LIMIT 100",(room,after)).fetchall(); con.close()
            self.send_response(200); self.send_header("Content-type","application/json"); self.end_headers(); self.wfile.write(json.dumps([dict(r) for r in rows]).encode()); return
    def do_POST(self):
        length = int(self.headers.get('Content-Length',0))
        body = self.rfile.read(length).decode() if length else "{}"
        if self.path == "/api/rooms":
            code = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(6))
            con = sqlite3.connect(DB); con.execute("INSERT INTO rooms VALUES (?)",(code,)); con.commit(); con.close()
            self.send_response(200); self.send_header("Content-type","application/json"); self.end_headers(); self.wfile.write(json.dumps({"code":code}).encode()); return
        if self.path.startswith("/api/chat/"):
            room = self.path.split("/")[-1].upper() if self.path.split("/")[-1] != "general" else "general"
            try: d = json.loads(body)
            except: d = {}
            nick = re.sub(r"\\s+"," ",str(d.get("nick",""))).strip()[:20]
            text = re.sub(r"\\s+"," ",str(d.get("text",""))).strip()[:500]
            if len(nick)<2 or not text:
                self.send_response(400); self.end_headers(); return
            con = sqlite3.connect(DB); con.execute("INSERT INTO messages (room,nick,text) VALUES (?,?,?)",(room,nick,text)); con.commit(); con.close()
            self.send_response(200); self.send_header("Content-type","application/json"); self.end_headers(); self.wfile.write(b'{"ok":true}'); return
    def log_message(self, *a): pass

port = int(os.environ.get("PORT", 5000))
print(f"Running on {port}")
HTTPServer(("0.0.0.0", port), H).serve_forever()
