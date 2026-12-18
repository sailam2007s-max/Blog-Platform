import os, sqlite3, secrets
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, g, abort
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "development-key-change-before-deployment")
DB = os.path.join(os.path.dirname(__file__), "blog_platform.db")

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys=ON")
    return g.db

@app.teardown_appcontext
def close_db(error=None):
    conn = g.pop("db", None)
    if conn: conn.close()

def init_db():
    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS posts(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, title TEXT NOT NULL, content TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS comments(id INTEGER PRIMARY KEY, post_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, content TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
    """)
    conn.commit(); conn.close()

def token():
    if "_token" not in session: session["_token"] = secrets.token_urlsafe(24)
    return session["_token"]
app.jinja_env.globals["csrf_token"] = token

@app.before_request
def csrf_check():
    if request.method == "POST":
        if not secrets.compare_digest(request.form.get("_csrf_token",""), session.get("_token","")):
            abort(400)

def signed_in(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in first.", "info"); return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

@app.context_processor
def user_context(): return {"current_user": session.get("username")}

@app.route("/")
def index():
    posts = db().execute("""SELECT p.*,u.username,(SELECT COUNT(*) FROM comments c WHERE c.post_id=p.id) comment_count
    FROM posts p JOIN users u ON u.id=p.user_id ORDER BY p.created_at DESC""").fetchall()
    return render_template("index.html", posts=posts)

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        username=request.form.get("username","").strip()
        email=request.form.get("email","").strip().lower()
        password=request.form.get("password","")
        if len(username)<3 or len(username)>30: flash("Username must be 3–30 characters.","error")
        elif "@" not in email: flash("Enter a valid email address.","error")
        elif len(password)<8: flash("Password must be at least 8 characters.","error")
        else:
            try:
                db().execute("INSERT INTO users(username,email,password_hash) VALUES(?,?,?)",(username,email,generate_password_hash(password)))
                db().commit(); flash("Account created. Please log in.","success"); return redirect(url_for("login"))
            except sqlite3.IntegrityError: flash("Username or email is already registered.","error")
    return render_template("register.html")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        identity=request.form.get("identity","").strip()
        user=db().execute("SELECT * FROM users WHERE username=? OR email=?",(identity,identity.lower())).fetchone()
        if user and check_password_hash(user["password_hash"],request.form.get("password","")):
            session.clear(); session["user_id"]=user["id"]; session["username"]=user["username"]
            flash("Welcome back!","success"); return redirect(url_for("index"))
        flash("Incorrect username/email or password.","error")
    return render_template("login.html")

@app.post("/logout")
@signed_in
def logout():
    session.clear(); flash("You have logged out.","info"); return redirect(url_for("index"))

@app.route("/post/new", methods=["GET","POST"])
@signed_in
def new_post():
    if request.method=="POST":
        title=request.form.get("title","").strip(); body=request.form.get("content","").strip()
        if not title or not body: flash("Title and content are required.","error")
        elif len(title)>140: flash("Title must be 140 characters or fewer.","error")
        else:
            db().execute("INSERT INTO posts(user_id,title,content) VALUES(?,?,?)",(session["user_id"],title,body))
            db().commit(); flash("Your post is published.","success"); return redirect(url_for("index"))
    return render_template("post_form.html",post=None)

@app.route("/post/<int:post_id>")
def view_post(post_id):
    post=db().execute("SELECT p.*,u.username FROM posts p JOIN users u ON u.id=p.user_id WHERE p.id=?",(post_id,)).fetchone()
    if not post: abort(404)
    comments=db().execute("SELECT c.*,u.username FROM comments c JOIN users u ON u.id=c.user_id WHERE c.post_id=? ORDER BY c.created_at",(post_id,)).fetchall()
    return render_template("post_detail.html",post=post,comments=comments)

@app.route("/post/<int:post_id>/edit", methods=["GET","POST"])
@signed_in
def edit_post(post_id):
    post=db().execute("SELECT * FROM posts WHERE id=?",(post_id,)).fetchone()
    if not post: abort(404)
    if post["user_id"]!=session["user_id"]: abort(403)
    if request.method=="POST":
        title=request.form.get("title","").strip(); body=request.form.get("content","").strip()
        if not title or not body: flash("Title and content are required.","error")
        elif len(title)>140: flash("Title must be 140 characters or fewer.","error")
        else:
            db().execute("UPDATE posts SET title=?,content=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",(title,body,post_id))
            db().commit(); flash("Post updated.","success"); return redirect(url_for("view_post",post_id=post_id))
    return render_template("post_form.html",post=post)

@app.post("/post/<int:post_id>/delete")
@signed_in
def delete_post(post_id):
    post=db().execute("SELECT * FROM posts WHERE id=?",(post_id,)).fetchone()
    if not post: abort(404)
    if post["user_id"]!=session["user_id"]: abort(403)
    db().execute("DELETE FROM posts WHERE id=?",(post_id,)); db().commit()
    flash("Post deleted.","info"); return redirect(url_for("index"))

@app.post("/post/<int:post_id>/comment")
@signed_in
def add_comment(post_id):
    if not db().execute("SELECT id FROM posts WHERE id=?",(post_id,)).fetchone(): abort(404)
    body=request.form.get("content","").strip()
    if not body: flash("Comment cannot be empty.","error")
    elif len(body)>1000: flash("Comment must be 1,000 characters or fewer.","error")
    else:
        db().execute("INSERT INTO comments(post_id,user_id,content) VALUES(?,?,?)",(post_id,session["user_id"],body))
        db().commit(); flash("Comment added.","success")
    return redirect(url_for("view_post",post_id=post_id)+"#comments")

@app.errorhandler(400)
def bad_request(e): return render_template("error.html",code=400,message="Invalid form security token. Go back and try again."),400
@app.errorhandler(403)
def forbidden(e): return render_template("error.html",code=403,message="You cannot manage another user's post."),403
@app.errorhandler(404)
def missing(e): return render_template("error.html",code=404,message="The requested page or post was not found."),404

if __name__=="__main__":
    init_db()
    app.run(debug=True)
