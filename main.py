import hashlib
import uuid
import os
from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from schema.schemas import subscription_schema
from config.database import collection_name
from dotenv import load_dotenv


load_dotenv()

app = FastAPI()
templates = Jinja2Templates(directory="templates")

# Mount static folder
app.mount("/static", StaticFiles(directory="static"), name="static")

# PayU Sandbox Credentials (from docs/test account)
PAYU_MERCHANT_KEY = os.getenv("PAYU_MERCHANT_KEY")
PAYU_MERCHANT_SALT = os.getenv("PAYU_MERCHANT_SALT")
PAYU_BASE_URL = os.getenv("PAYU_BASE_URL")
print("KEY:", PAYU_MERCHANT_KEY)
print("SALT:", PAYU_MERCHANT_SALT)
print("URL:", PAYU_BASE_URL)

# Subscription Plans
plans = {
    "silver": {"amount": "100", "info": "Silver Subscription"},
    "gold": {"amount": "200", "info": "Gold Subscription"},
    "platinum": {"amount": "500", "info": "Platinum Subscription"}
}

@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    """Landing page - choose plan"""
    return templates.TemplateResponse("index.html", {"request": request, "plans": plans})


@app.post("/create-subscription", response_class=HTMLResponse)
def create_subscription(
    request: Request,
    firstname: str = Form(...),
    email: str = Form(...),
    phone: str = Form(...),
    plan: str = Form(...)
):
    """Create PayU Subscription Form"""
    if plan not in plans:
        return {"error": "Invalid plan selected"}

    txnid = str(uuid.uuid4())[:20]
    amount = plans[plan]["amount"]
    productinfo = plans[plan]["info"]



    # Hash string format
    # key|txnid|amount|productinfo|firstname|email|||||||||||salt
    hash_str = f"{PAYU_MERCHANT_KEY}|{txnid}|{amount}|{productinfo}|{firstname}|{email}|||||||||||{PAYU_MERCHANT_SALT}"
    hashh = hashlib.sha512(hash_str.encode("utf-8")).hexdigest().lower()
    print(hashh)

    subscription_data = subscription_schema({
        "firstname":firstname,
        "email": email,
        "phone":phone,
        "plan":plan,
        "txnid": txnid,
        "amount":amount,
        "productinfo": productinfo,
        "status" : "pending"
    })
    collection_name.insert_one(subscription_data)

    print("subscription saved in mongodb", subscription_data)

    return templates.TemplateResponse("pay_form.html", {
        "request": request,
        "payu_url": PAYU_BASE_URL,
        "key": PAYU_MERCHANT_KEY,
        "txnid": txnid,
        "amount": amount,
        "productinfo": productinfo,
        "firstname": firstname,
        "email": email,
        "phone": phone,
        "surl": "http://127.0.0.1:8000/payment-success",
        "furl": "http://127.0.0.1:8000/payment-failure",
        "hash": hashh
    })



@app.post("/payment-success", response_class=HTMLResponse)
def payment_success(
    request: Request,
    firstname: str = Form(""),
    txnid: str = Form(""),
    amount: str = Form(""),
    productinfo: str = Form("")
):
    
    collection_name.update_one(
        {"txnid" :txnid},
        {"$set" :{"status" : "SUCCESS"}}
    )
    """Handle Payment Success"""
    return templates.TemplateResponse("success.html", {
        "request": request,
        "firstname": firstname,
        "txnid": txnid,
        "amount": amount,
        "plan": productinfo
    })


@app.post("/payment-failure", response_class=HTMLResponse)
def payment_failure(
    request: Request,
    firstname: str = Form(""),
    txnid: str = Form(""),
    amount: str = Form(""),
    productinfo: str = Form("")
):
    
    collection_name.update_one(
        {"txnid": txnid},
        {"$set": {"status": "FAILED"}}
    )

    """Handle Payment Failure"""
    return templates.TemplateResponse("failure.html", {
        "request": request,
        "firstname": firstname,
        "txnid": txnid,
        "amount": amount,
        "plan": productinfo
    })


@app.post("/payu-webhook")
async def payu_webhook(request: Request):
    form = await request.form()
    print("🚀 Webhook received:", dict(form))  # log incoming data
    txnid = form.get("txnid")
    status = form.get("status")   # "success" or "failure"
    received_hash = form.get("hash")

    amount = form.get("amount")
    productinfo = form.get("productinfo")
    firstname = form.get("firstname")
    email = form.get("email")

    # Re-generate hash for verification
    hash_str = f"{PAYU_MERCHANT_SALT}|{status}|||||||||||{email}|{firstname}|{productinfo}|{amount}|{txnid}|{PAYU_MERCHANT_KEY}"
    generated_hash = hashlib.sha512(hash_str.encode('utf-8')).hexdigest().lower()

    if received_hash != generated_hash:
        return {"error": "Invalid hash from PayU"}

    # Update MongoDB subscription status
    collection_name.update_one(
        {"txnid": txnid},
        {"$set": {"status": status.upper()}}
    )

    return {"message": "Webhook received", "status": status}