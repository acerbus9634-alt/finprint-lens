import tempfile
from app import create_app
def test_health():
    tmp=tempfile.NamedTemporaryFile(suffix=".db")
    app=create_app({"TESTING":True,"SQLALCHEMY_DATABASE_URI":"sqlite:///"+tmp.name,"UPLOAD_FOLDER":tempfile.mkdtemp(),"SECRET_KEY":"test"})
    response=app.test_client().get("/health")
    assert response.status_code==200
    assert response.json["status"]=="ok"
