import uuid
from pathlib import Path
from flask import Flask,render_template,request,redirect,url_for,flash,jsonify
from werkzeug.utils import secure_filename
from config import Config
from models import db,Document,DocumentPage,Analysis,Clause,ChatMessage,EmailDraft
from services.document_processor import extract_document
from services.ai_service import analyze_document,answer_question,generate_email

def create_app(test_config=None):
    app=Flask(__name__); app.config.from_object(Config)
    if test_config: app.config.update(test_config)
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True,exist_ok=True)
    Path(app.instance_path).mkdir(parents=True,exist_ok=True)
    db.init_app(app)
    with app.app_context(): db.create_all()
    @app.context_processor
    def inject_config(): return {"ai_configured":bool(app.config.get("GEMINI_API_KEY"))}
    @app.route("/")
    def index(): return render_template("index.html")
    @app.route("/dashboard")
    def dashboard():
        docs=Document.query.order_by(Document.created_at.desc()).all()
        return render_template("dashboard.html",documents=docs,total=len(docs),high=Clause.query.filter_by(risk_level="HIGH").count())
    @app.route("/upload",methods=["GET","POST"])
    def upload():
        if request.method=="GET": return render_template("upload.html")
        f=request.files.get("document")
        if not f or not f.filename:
            flash("Choose a document first.","error"); return redirect(url_for("upload"))
        name=secure_filename(f.filename); ext=Path(name).suffix.lower().lstrip(".")
        if ext not in app.config["ALLOWED_EXTENSIONS"]:
            flash("Unsupported format. Upload PDF, JPG, JPEG or PNG.","error"); return redirect(url_for("upload"))
        stored=uuid.uuid4().hex+"."+ext; path=Path(app.config["UPLOAD_FOLDER"])/stored; f.save(path)
        try:
            pages=extract_document(path)
            doc=Document(filename=name,stored_name=stored,status="processed")
            db.session.add(doc); db.session.flush()
            for p in pages: db.session.add(DocumentPage(document_id=doc.id,page_number=p["page_number"],text=p["text"]))
            db.session.commit(); return redirect(url_for("analyze",document_id=doc.id))
        except Exception as exc:
            db.session.rollback(); path.unlink(missing_ok=True)
            flash(f"Document processing failed: {exc}","error"); return redirect(url_for("upload"))
    @app.route("/document/<int:document_id>/analyze",methods=["GET","POST"])
    def analyze(document_id):
        doc=Document.query.get_or_404(document_id)
        if request.method=="POST" or not doc.analysis:
            pages=[{"page_number":p.page_number,"text":p.text} for p in doc.extracted_pages]
            result,mode=analyze_document(pages)
            if doc.analysis: db.session.delete(doc.analysis); db.session.flush()
            a=Analysis(document_id=doc.id,document_type=result.get("document_type","Unknown"),
              summary=result.get("summary",""),risk_summary=result.get("overall_risk_summary",""),mode=mode)
            db.session.add(a); db.session.flush()
            for c in result.get("clauses",[]):
                if not c.get("exact_quote"): continue
                db.session.add(Clause(analysis_id=a.id,clause_type=c.get("clause_type","Other"),
                  risk_level=c.get("risk_level","MEDIUM"),reason=c.get("reason",""),exact_quote=c["exact_quote"],
                  page_ref=int(c.get("page_ref",1)),suggested_action=c.get("suggested_action","")))
            db.session.commit()
        return render_template("analysis.html",document=doc,analysis=doc.analysis)
    @app.route("/assistant/<int:document_id>",methods=["GET","POST"])
    def assistant(document_id):
        doc=Document.query.get_or_404(document_id)
        if request.method=="POST":
            q=request.form.get("question","").strip()
            if q:
                pages=[{"page_number":p.page_number,"text":p.text} for p in doc.extracted_pages]
                ans=answer_question(q,pages)
                import json
                db.session.add(ChatMessage(document_id=doc.id,role="user",message=q))
                db.session.add(ChatMessage(document_id=doc.id,role="assistant",message=ans["answer"],
                  citations=json.dumps({"quote":ans["quote"],"page":ans["page"],"explanation":ans["explanation"]},ensure_ascii=False)))
                db.session.commit()
            else: flash("Enter a question.","error")
        msgs=ChatMessage.query.filter_by(document_id=doc.id).order_by(ChatMessage.created_at.asc()).all()
        return render_template("assistant.html",document=doc,messages=msgs)
    @app.route("/email/<int:document_id>",methods=["GET","POST"])
    def email(document_id):
        doc=Document.query.get_or_404(document_id); clauses=doc.analysis.clauses if doc.analysis else []; draft=None
        if request.method=="POST":
            cid=request.form.get("clause_id",type=int)
            c=Clause.query.filter_by(id=cid,analysis_id=doc.analysis.id).first() if doc.analysis else None
            if c:
                subject,body=generate_email({"clause_type":c.clause_type,"exact_quote":c.exact_quote},request.form.get("action","Request clarification"))
                draft=EmailDraft(document_id=doc.id,subject=subject,body=body); db.session.add(draft); db.session.commit()
            else: flash("Select a valid clause.","error")
        return render_template("email.html",document=doc,clauses=clauses,draft=draft)
    @app.route("/document/<int:document_id>/delete",methods=["POST"])
    def delete_document(document_id):
        doc=Document.query.get_or_404(document_id); (Path(app.config["UPLOAD_FOLDER"])/doc.stored_name).unlink(missing_ok=True)
        ChatMessage.query.filter_by(document_id=doc.id).delete(); EmailDraft.query.filter_by(document_id=doc.id).delete()
        db.session.delete(doc); db.session.commit(); flash("Document and associated records deleted.","success")
        return redirect(url_for("dashboard"))
    @app.errorhandler(413)
    def too_large(_):
        flash("File is too large. Check the configured upload limit.","error"); return redirect(url_for("upload"))
    @app.route("/health")
    def health(): return jsonify({"status":"ok","ai_configured":bool(app.config.get("GEMINI_API_KEY"))})
    return app
app=create_app()
if __name__=="__main__": app.run(debug=True)
