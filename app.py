
from flask import Flask,jsonify,request,session
import secrets
import os
from flask_cors import CORS
from pymongo import MongoClient
from dotenv import load_dotenv
from bson import ObjectId
from bson.errors import InvalidId

load_dotenv()

app=Flask(__name__)
app.secret_key=os.getenv("SECRET_KEY") or secrets.token_hex(32)
app.config["SESSION_COOKIE_SAMESITE"]="Lax"
app.config["SESSION_COOKIE_SECURE"]=False

CORS(app,supports_credentials=True,origins=["http://127.0.0.1:5500"])

mongo_uri=os.getenv("MONGO_URI")
db_name=os.getenv("DB_NAME","gowri_portfolio")

client=MongoClient(mongo_uri,serverSelectionTimeoutMS=5000)
db=client[db_name]

@app.route("/")
def home():
    return jsonify({"message":"Portfolio Backend Running"})

@app.route("/api/health")
def health():
    try:
        client.admin.command("ping")
        return jsonify({"status":"success","message":"MongoDB Connected Successfully"})
    except Exception:
        return jsonify({"status":"error","message":"MongoDB connection failed"}),500

@app.route("/api/projects",methods=["GET"])
def get_projects():
    projects=list(db.projects.find())
    for project in projects:
        project["_id"]=str(project["_id"])
    return jsonify(projects)

@app.route("/api/projects/add",methods=["POST"])
def add_project():
    if not session.get("admin_logged_in"):
        return jsonify({"message":"Please login first"}),401

    project=request.get_json()

    if not isinstance(project,dict):
        return jsonify({"message":"Invalid project data"}),400

    title=project.get("title")
    category=project.get("category")
    description=project.get("description")
    technology=project.get("technology",[])

    if not all(isinstance(value,str) for value in [title,category,description]):
        return jsonify({"message":"Invalid project details"}),400

    if not title.strip() or not category.strip() or not description.strip():
        return jsonify({"message":"All fields are required"}),400

    if not isinstance(technology,list) or not all(isinstance(item,str) for item in technology):
        return jsonify({"message":"Invalid technologies"}),400

    db.projects.insert_one({
        "title":title.strip(),
        "category":category.strip(),
        "description":description.strip(),
        "technology":[item.strip() for item in technology if item.strip()]
    })

    return jsonify({"message":"Project added successfully"}),201

@app.route("/api/projects/delete/<project_id>",methods=["DELETE"])
def delete_project(project_id):
    if not session.get("admin_logged_in"):
        return jsonify({"message":"Please login first"}),401

    try:
        result=db.projects.delete_one({"_id":ObjectId(project_id)})
    except InvalidId:
        return jsonify({"message":"Invalid project ID"}),400

    if result.deleted_count==0:
        return jsonify({"message":"Project not found"}),404

    return jsonify({"message":"Project deleted successfully"}),200

@app.route("/api/projects/update/<project_id>",methods=["PUT"])
def update_project(project_id):
    if not session.get("admin_logged_in"):
        return jsonify({"message":"Please login first"}),401

    project=request.get_json()

    if not isinstance(project,dict):
        return jsonify({"message":"Project details required"}),400

    title=project.get("title")
    category=project.get("category")
    description=project.get("description")
    technology=project.get("technology",[])

    if not all(isinstance(value,str) for value in [title,category,description]):
        return jsonify({"message":"Invalid project details"}),400

    if not title.strip() or not category.strip() or not description.strip():
        return jsonify({"message":"All fields are required"}),400

    if not isinstance(technology,list) or not all(isinstance(item,str) for item in technology):
        return jsonify({"message":"Invalid technologies"}),400

    try:
        result=db.projects.update_one(
            {"_id":ObjectId(project_id)},
            {"$set":{
                "title":title.strip(),
                "category":category.strip(),
                "description":description.strip(),
                "technology":[item.strip() for item in technology if item.strip()]
            }}
        )
    except InvalidId:
        return jsonify({"message":"Invalid project ID"}),400

    if result.matched_count==0:
        return jsonify({"message":"Project not found"}),404

    return jsonify({"message":"Project updated successfully"}),200

@app.route("/api/profile",methods=["GET"])
def get_profile():
    profile=db.profile.find_one({"type":"main"},{"_id":0,"type":0})
    if not profile:
        return jsonify({})
    return jsonify(profile)

@app.route("/api/profile/update",methods=["PUT"])
def update_profile():
    if not session.get("admin_logged_in"):
        return jsonify({"message":"Please login first"}),401

    profile=request.get_json()

    if not isinstance(profile,dict):
        return jsonify({"message":"Invalid profile details"}),400

    fields=["name","title","tagline","intro","about","email","github","linkedin"]

    if not all(isinstance(profile.get(field),str) for field in fields):
        return jsonify({"message":"Please provide all profile fields"}),400

    if not profile["name"].strip():
        return jsonify({"message":"Name is required"}),400

    db.profile.update_one(
        {"type":"main"},
        {"$set":{field:profile[field].strip() for field in fields},
         "$setOnInsert":{"type":"main"}},
        upsert=True
    )

    return jsonify({"message":"Profile updated successfully"}),200

@app.route("/api/contact",methods=["POST"])
def add_contact():
    message=request.get_json()

    if not isinstance(message,dict):
        return jsonify({"message":"Message data is required"}),400

    name=message.get("name")
    email=message.get("email")
    content=message.get("message")

    if not all(isinstance(value,str) for value in [name,email,content]):
        return jsonify({"message":"Invalid message details"}),400

    if not name.strip() or not email.strip() or not content.strip():
        return jsonify({"message":"All fields are required"}),400

    db.messages.insert_one({
        "name":name.strip(),
        "email":email.strip(),
        "message":content.strip()
    })

    return jsonify({"message":"Contact message saved successfully"}),201

@app.route("/api/admin/login",methods=["POST"])
def admin_login():
    details=request.get_json()

    if not isinstance(details,dict):
        return jsonify({"message":"Login details required"}),400

    username=os.getenv("ADMIN_USERNAME")
    password=os.getenv("ADMIN_PASSWORD")

    if details.get("username")==username and details.get("password")==password:
        session.clear()
        session["admin_logged_in"]=True
        return jsonify({"message":"Admin login successful"}),200

    return jsonify({"message":"Invalid username or password"}),401

@app.route("/api/admin/logout",methods=["POST"])
def admin_logout():
    session.clear()
    return jsonify({"message":"Logged out successfully"})

@app.route("/api/admin/messages",methods=["GET"])
def admin_messages():
    if not session.get("admin_logged_in"):
        return jsonify({"message":"Please login first"}),401

    messages=list(db.messages.find({},{"_id":0}))
    return jsonify(messages)

@app.route("/api/education",methods=["GET"])
def get_education():
    education=list(db.education.find({},{"_id":0}))
    return jsonify(education)

@app.route("/api/education/add",methods=["POST"])
def add_education():
    if not session.get("admin_logged_in"):
        return jsonify({"message":"Please login first"}),401

    item=request.get_json()

    if not isinstance(item,dict):
        return jsonify({"message":"Invalid education details"}),400

    fields=["degree","institution","period","description"]

    if not all(isinstance(item.get(field),str) for field in fields):
        return jsonify({"message":"Please provide all fields"}),400

    if not all(item[field].strip() for field in fields):
        return jsonify({"message":"All fields are required"}),400

    db.education.insert_one({
        field:item[field].strip() for field in fields
    })

    return jsonify({"message":"Education added successfully"}),201

@app.route("/api/skills",methods=["GET"])
def get_skills():
    skills=list(db.skills.find({},{"_id":0}))
    return jsonify(skills)

@app.route("/api/skills/add",methods=["POST"])
def add_skill():
    if not session.get("admin_logged_in"):
        return jsonify({"message":"Please login first"}),401

    item=request.get_json()

    if not isinstance(item,dict):
        return jsonify({"message":"Invalid skill details"}),400

    name=item.get("name")
    category=item.get("category")

    if not isinstance(name,str) or not isinstance(category,str):
        return jsonify({"message":"Invalid skill details"}),400

    if not name.strip() or not category.strip():
        return jsonify({"message":"All fields are required"}),400

    db.skills.insert_one({
        "name":name.strip(),
        "category":category.strip()
    })

    return jsonify({"message":"Skill added successfully"}),201

@app.route("/api/certificates",methods=["GET"])
def get_certificates():
    certificates=list(db.certificates.find({},{"_id":0}))
    return jsonify(certificates)

@app.route("/api/certificates/add",methods=["POST"])
def add_certificate():
    if not session.get("admin_logged_in"):
        return jsonify({"message":"Please login first"}),401

    item=request.get_json()

    if not isinstance(item,dict):
        return jsonify({"message":"Invalid certificate details"}),400

    title=item.get("title")
    issuer=item.get("issuer")
    file=item.get("file","")

    if not all(isinstance(value,str) for value in [title,issuer,file]):
        return jsonify({"message":"Invalid certificate details"}),400

    if not title.strip() or not issuer.strip():
        return jsonify({"message":"Title and issuer are required"}),400

    db.certificates.insert_one({
        "title":title.strip(),
        "issuer":issuer.strip(),
        "file":file.strip()
    })

    return jsonify({"message":"Certificate added successfully"}),201

@app.route("/api/achievements",methods=["GET"])
def get_achievements():
    achievements=list(db.achievements.find({},{"_id":0}))
    return jsonify(achievements)

@app.route("/api/achievements/add",methods=["POST"])
def add_achievement():
    if not session.get("admin_logged_in"):
        return jsonify({"message":"Please login first"}),401

    item=request.get_json()

    if not isinstance(item,dict):
        return jsonify({"message":"Invalid achievement details"}),400

    title=item.get("title")
    description=item.get("description")

    if not isinstance(title,str) or not isinstance(description,str):
        return jsonify({"message":"Invalid achievement details"}),400

    if not title.strip() or not description.strip():
        return jsonify({"message":"All fields are required"}),400

    db.achievements.insert_one({
        "title":title.strip(),
        "description":description.strip()
    })

    return jsonify({"message":"Achievement added successfully"}),201

if __name__=="__main__":
    app.run(debug=True,port=5000)
