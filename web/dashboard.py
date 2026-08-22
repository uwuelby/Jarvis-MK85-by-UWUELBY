from flask import Flask, render_template_string, jsonify
from pathlib import Path
import psutil
import json
import requests

LOG = Path("remote_commands.log")
MEM = Path("memory/long_term.json")
app = Flask(__name__)

TEMPLATE = """
<!doctype html>
<title>Jarvis Dashboard</title>
<style>
 body{background:#070709;color:#cfefff;font-family:Segoe UI,monospace}
 .box{padding:12px;border:1px solid #233;width:95%;margin:12px}
</style>
<h1>Jarvis Dashboard</h1>
<div class=box>
<h3>Agent Status</h3>
<div id="agent_status">loading...</div>
</div>
<div class=box>
<h3>Recent Remote Commands</h3>
<pre id="logs">{{ logs }}</pre>
</div>
<div class=box>
<h3>Processes (top 10)</h3>
<ul id="procs">{% for p in procs %}<li>{{p}}</li>{% endfor %}</ul>
</div>
<div class=box>
<h3>Memory Snapshot</h3>
<pre id="mem">{{ mem }}</pre>
</div>

<script>
async function refresh(){
    try{
        let r = await fetch('/api/logs');
        let j = await r.json();
        document.getElementById('logs').textContent = j.logs;
    }catch(e){console.log(e)}
    try{
        let s = await fetch('http://127.0.0.1:9000/status');
        if(s.ok){
            let js = await s.json();
            document.getElementById('agent_status').textContent = JSON.stringify(js);
        }else{
            document.getElementById('agent_status').textContent = 'No agent status (main API unreachable)';
        }
    }catch(e){
        document.getElementById('agent_status').textContent = 'No agent status (error)';
    }
}
setInterval(refresh, 2000);
refresh();
</script>
"""


@app.route("/")
def index():
    logs = "" if not LOG.exists() else "\n".join(LOG.read_text(encoding="utf-8").splitlines()[-50:])
    if MEM.exists():
        mem = MEM.read_text(encoding="utf-8")
    else:
        mem = "{}"
    procs = []
    for p in psutil.process_iter(['pid','name','cpu_percent']):
        try:
            procs.append(f"{p.info['pid']} {p.info['name']} cpu={p.info['cpu_percent']}")
        except Exception:
            continue
    procs = sorted(procs, key=lambda s: float(s.split('cpu=')[-1] or 0), reverse=True)[:10]
    return render_template_string(TEMPLATE, logs=logs, procs=procs, mem=mem)


@app.route("/api/logs")
def api_logs():
    logs = "" if not LOG.exists() else "\n".join(LOG.read_text(encoding="utf-8").splitlines()[-200:])
    return jsonify({'logs': logs})


@app.route('/api/agent_status')
def api_agent_status():
    try:
        r = requests.get('http://127.0.0.1:9000/status', timeout=1.0)
        return jsonify(r.json())
    except Exception as e:
        return jsonify({'error': str(e)})


def serve_dashboard():
    try:
        import waitress
        waitress.serve(app, host="127.0.0.1", port=8050)
        return
    except Exception:
        pass

    app.run(port=8050, host="127.0.0.1", debug=False, use_reloader=False)


if __name__ == "__main__":
    serve_dashboard()
