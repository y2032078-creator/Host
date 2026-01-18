import os, zipfile, subprocess, threading, queue, shutil, uuid
from flask import Flask, render_template_string, request, redirect, Response, session

app = Flask(__name__)
app.secret_key = str(uuid.uuid4())

# ক্লাউড স্টোরেজ পাথ ম্যানেজমেন্ট (Render এর জন্য ফিক্সড)
UPLOAD_BASE = "/tmp/upload_file"
os.makedirs(UPLOAD_BASE, exist_ok=True)

user_processes = {}
user_logs = {}

# --- প্রিমিয়াম সাইবারপাঙ্ক গেমিং UI ---
GAMING_UI = """
<!DOCTYPE html>
<html lang="bn">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>NEXUS CLOUD OS</title>
    <style>
        :root { --neon: #00f2ff; --pink: #ff00ea; --bg: #0a0b10; }
        body { background: var(--bg); color: #fff; font-family: 'Segoe UI', sans-serif; margin: 0; padding: 15px; }
        .card { background: rgba(17, 25, 40, 0.9); border: 2px solid var(--neon); padding: 25px; border-radius: 20px; box-shadow: 0 0 20px rgba(0, 242, 255, 0.2); }
        #terminal { background: #000; color: #00ff88; padding: 15px; height: 250px; overflow-y: auto; font-family: monospace; border-left: 4px solid var(--pink); border-radius: 10px; font-size: 12px; margin: 15px 0; }
        .btn { padding: 12px 20px; border-radius: 10px; border: none; font-weight: bold; cursor: pointer; text-transform: uppercase; transition: 0.3s; }
        .btn-run { background: var(--neon); color: #000; }
        .btn-stop { background: var(--pink); color: #fff; width: 100%; margin-top: 10px; }
        .upload-zone { border: 2px dashed var(--pink); padding: 30px; text-align: center; border-radius: 15px; color: var(--pink); cursor: pointer; margin-bottom: 20px; }
    </style>
</head>
<body>
    <div class="container" style="max-width: 550px; margin: auto;">
        <h1 style="text-align:center; color:var(--neon); text-shadow: 0 0 10px var(--neon);">NEXUS_CLOUD_V4</h1>
        
        {% if not session.get('username') %}
        <div class="card" style="text-align:center;">
            <h3 style="color:var(--pink);">সিস্টেমে লগইন করুন</h3>
            <form action="/login" method="post">
                <input type="text" name="u" placeholder="Username" style="width:85%; padding:15px; background:#000; color:#fff; border:1px solid var(--neon); border-radius:10px; margin-bottom:20px;" required>
                <button type="submit" class="btn btn-run" style="width:90%;">LOGIN</button>
            </form>
        </div>
        {% else %}
        <div style="display:flex; justify-content:space-between; margin-bottom:15px;">
            <span>ইউজার: <b style="color:var(--neon);">{{ session['username'] }}</b></span>
            <a href="/logout" style="color:var(--pink); text-decoration:none;">[লগআউট]</a>
        </div>

        {% if is_running %}
        <div class="card">
            <div id="terminal">> ক্লাউড বুট হচ্ছে...<br></div>
            <script>
                var term = document.getElementById('terminal');
                var source = new EventSource("/stream");
                source.onmessage = function(e) { if(e.data.trim()){ term.innerHTML += "> " + e.data + "<br>"; term.scrollTop = term.scrollHeight; }};
            </script>
            <form action="/stop" method="post"><button class="btn btn-stop">STOP BOT</button></form>
        {% endif %}

        <div class="upload-zone" onclick="document.getElementById('fu').click()">
            <form action="/upload" method="post" enctype="multipart/form-data">
                <input type="file" name="file" id="fu" onchange="this.form.submit()" style="display:none;">
                <span>⚡ ফাইল বা জিপ আপলোড করুন ⚡</span>
            </form>
        </div>

        <div class="card">
            <p style="color:var(--neon); font-size:12px;">ফাইল ম্যানেজার:</p>
            {% for f in files %}
            <div style="display:flex; justify-content:space-between; margin-bottom:10px; background:rgba(255,255,255,0.05); padding:10px; border-radius:8px;">
                <span style="font-size:12px;">{{ f }}</span>
                <div>
                    {% if f.endswith('.zip') %}<a href="/unzip/{{ f }}" class="btn" style="background:#ffcc00; color:#000; padding:5px 10px; font-size:10px;">EXTRACT</a>
                    {% elif f.endswith('.py') %}
                    <form action="/run" method="post" style="display:inline;">
                        <input type="hidden" name="fn" value="{{ f }}">
                        <button type="submit" class="btn btn-run" style="padding:5px 10px; font-size:10px;">RUN</button>
                    </form>
                    {% endif %}
                </div>
            </div>
            {% endfor %}
        </div>
        {% endif %}
    </div>
</body>
</html>
"""

# --- সার্ভার লজিক (ক্লাউড ফিক্সড) ---

@app.route('/login', methods=['POST'])
def login():
    u = request.form.get('u').strip().replace(" ", "_")
    if u:
        session['username'] = u
        os.makedirs(os.path.join(UPLOAD_BASE, u), exist_ok=True)
    return redirect('/')

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')

@app.route('/')
def home():
    if not session.get('username'): return render_template_string(GAMING_UI)
    u_id = session['username']
    u_path = os.path.join(UPLOAD_BASE, u_id)
    files = []
    for root, dirs, fnames in os.walk(u_path):
        for f in fnames: files.append(os.path.relpath(os.path.join(root, f), u_path))
    return render_template_string(GAMING_UI, files=files, is_running=(u_id in user_processes))

@app.route('/upload', methods=['POST'])
def upload():
    f = request.files.get('file')
    if f and session.get('username'):
        f.save(os.path.join(UPLOAD_BASE, session['username'], f.filename))
    return redirect('/')

@app.route('/unzip/<path:name>')
def unzip(name):
    u_path = os.path.join(UPLOAD_BASE, session['username'])
    with zipfile.ZipFile(os.path.join(u_path, name), 'r') as z: z.extractall(u_path)
    return redirect('/')

@app.route('/run', methods=['POST'])
def run_bot():
    u_id = session['username']
    fn = request.form.get('fn')
    full_path = os.path.abspath(os.path.join(UPLOAD_BASE, u_id, fn))
    if u_id in user_processes: user_processes[u_id].terminate()
    proc = subprocess.Popen(['python', '-u', full_path], cwd=os.path.dirname(full_path), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    user_processes[u_id], user_logs[u_id] = proc, queue.Queue(maxsize=50)
    def log_capture(p, uid):
        while True:
            line = p.stdout.readline()
            if not line: break
            if uid in user_logs: user_logs[uid].put(line.decode('utf-8').strip())
    threading.Thread(target=log_capture, args=(proc, u_id), daemon=True).start()
    return redirect('/')

@app.route('/stream')
def stream():
    u_id = session.get('username')
    def gen():
        while u_id in user_logs:
            try: yield f"data: {user_logs[u_id].get(timeout=10)}\n\n"
            except: yield "data: \n\n"
    return Response(gen(), mimetype='text/event-stream')

@app.route('/stop', methods=['POST'])
def stop():
    u_id = session.get('username')
    if u_id in user_processes:
        user_processes[u_id].terminate()
        del user_processes[u_id], user_logs[u_id]
    return redirect('/')

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port)
