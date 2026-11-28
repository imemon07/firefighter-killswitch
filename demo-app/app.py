import os
import logging
import traceback
from flask import Flask, jsonify
from flagsmith import Flagsmith
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

# Configure error logging to demo-app/app.log
log_path = os.path.join(os.path.dirname(__file__), "app.log")
logging.basicConfig(
    filename=log_path,
    level=logging.ERROR,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

flagsmith = Flagsmith(
    environment_key=os.getenv("FLAGSMITH_ENV_KEY") or os.getenv("FLAGSMITH_CLIENT_KEY")
)

@app.route("/")
def home():
    return "<h1>KapsLabs Store</h1><p>Go to <a href='/checkout'>/checkout</a> to test.</p>"

@app.route("/checkout")
def checkout():
    flags = flagsmith.get_environment_flags()

    # Flagsmith Feature Flag check
    if flags.is_feature_enabled("new_checkout_flow"):
        try:
            # Intentional Production Bug (Division by zero)
            cart_total = 1000
            discount_factor = 0
            final_price = cart_total / discount_factor
            return jsonify({"status": "success", "total": final_price}), 200
        except Exception as e:
            error_trace = traceback.format_exc()
            logging.error(f"Checkout crashed!\n{error_trace}")
            return jsonify({"status": "error", "message": "500 Internal Server Error in New Checkout!"}), 500
    else:
        # Safe Old Checkout Flow
        return jsonify({"status": "success", "message": "Checkout Successful (Safe Legacy Flow)", "total": 1000}), 200

if __name__ == "__main__":
    app.run(port=5000, debug=False)
