from flask import Flask, request

app = Flask(__name__)


@app.route('/command', methods=['POST'])
def handle_command():
    cmd = request.form.get('cmd')
    print(f'Received command: {cmd}')
    return f'Executing: {cmd}'


def serve_app():
    try:
        import waitress
        waitress.serve(app, host='0.0.0.0', port=5000)
        return
    except Exception:
        pass

    # Fallback: Flask dev server without auto-reloader to avoid noisy development-server warnings.
    app.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False)


if __name__ == '__main__':
    serve_app()
