from flask import Flask, request  
app = Flask(__name__)  
  
@app.route('/command', methods=['POST'])  
def handle_command():  
    cmd = request.form.get('cmd')  
    print(f'Received command: {cmd}')  
    return f'Executing: {cmd}'  
  
if __name__ == '__main__':  
    app.run(host='0.0.0.0', port=5000) 
