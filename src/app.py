from flask import Flask


app = Flask(__name__)


@app.route("/")
def home():
    return "<!doctype html><html lang='en'><head><meta charset='utf-8'><title>WordMate</title></head><body><h1>WordMate</h1></body></html>"


if __name__ == "__main__":
    app.run(debug=True)
