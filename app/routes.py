import os
from functools import wraps
from flask import Blueprint, render_template, request, redirect, url_for, session, jsonify, current_app
from werkzeug.utils import secure_filename
from app import db
from app.models import Rag, Document, Settings
from app.services import process_document, search_rag, delete_document, delete_rag
from config import Config

main_bp = Blueprint('main', __name__)
api_bp = Blueprint('api', __name__)


def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('authenticated'):
            return redirect(url_for('main.login'))
        return f(*args, **kwargs)
    return decorated_function


def api_key_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        api_key = request.headers.get('X-API-Key')
        if api_key != Config.API_KEY:
            return jsonify({'error': 'API Key inválida'}), 401
        return f(*args, **kwargs)
    return decorated_function


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in Config.ALLOWED_EXTENSIONS


@main_bp.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        api_key = request.form.get('api_key')
        if api_key == Config.API_KEY:
            session['authenticated'] = True
            return redirect(url_for('main.dashboard'))
        error = 'Chave de API inválida'
    return render_template('login.html', error=error)


@main_bp.route('/logout')
def logout():
    session.pop('authenticated', None)
    return redirect(url_for('main.login'))


@main_bp.route('/')
@login_required
def dashboard():
    rags = Rag.query.order_by(Rag.created_at.desc()).all()
    return render_template('dashboard.html', rags=rags, api_key=Config.API_KEY)


@main_bp.route('/rag/new', methods=['GET', 'POST'])
@login_required
def create_rag():
    if request.method == 'POST':
        name = request.form.get('name')
        description = request.form.get('description')
        
        if not name:
            return render_template('create_rag.html', error='Nome é obrigatório')
        
        rag = Rag(name=name, description=description)
        db.session.add(rag)
        db.session.commit()
        
        return redirect(url_for('main.manage_rag', rag_id=rag.id))
    
    return render_template('create_rag.html')


@main_bp.route('/rag/<rag_id>')
@login_required
def manage_rag(rag_id):
    rag = Rag.query.get_or_404(rag_id)
    return render_template('manage_rag.html', rag=rag, api_key=Config.API_KEY)


@main_bp.route('/rag/<rag_id>/upload', methods=['POST'])
@login_required
def upload_file(rag_id):
    rag = Rag.query.get_or_404(rag_id)
    
    if 'file' not in request.files:
        return jsonify({'error': 'Nenhum arquivo enviado'}), 400
    
    file = request.files['file']
    
    if file.filename == '':
        return jsonify({'error': 'Nenhum arquivo selecionado'}), 400
    
    if not allowed_file(file.filename):
        return jsonify({'error': 'Tipo de arquivo não permitido. Use: txt, md, pdf, csv, xls, xlsx, doc, docx, odt'}), 400
    
    settings = Settings.query.first()
    if not settings or not settings.openai_api_key:
        return jsonify({'error': 'Configure a API Key da OpenAI nas Configurações'}), 400
    
    filename = secure_filename(file.filename)
    filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath)
    
    try:
        file_size = os.path.getsize(filepath)
        document = process_document(rag_id, filepath, file.filename, file_size)
        return jsonify({'success': True, 'document': document.to_dict()})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if os.path.exists(filepath):
            os.remove(filepath)


@main_bp.route('/rag/<rag_id>/document/<document_id>/delete', methods=['POST'])
@login_required
def delete_doc(rag_id, document_id):
    if delete_document(document_id):
        return jsonify({'success': True})
    return jsonify({'error': 'Documento não encontrado'}), 404


@main_bp.route('/rag/<rag_id>/delete', methods=['POST'])
@login_required
def delete_rag_route(rag_id):
    if delete_rag(rag_id):
        return jsonify({'success': True})
    return jsonify({'error': 'RAG não encontrado'}), 404


@main_bp.route('/settings', methods=['GET', 'POST'])
@login_required
def settings():
    settings_obj = Settings.query.first()
    
    if request.method == 'POST':
        openai_key = request.form.get('openai_api_key')
        
        if settings_obj:
            settings_obj.openai_api_key = openai_key
        else:
            settings_obj = Settings(openai_api_key=openai_key)
            db.session.add(settings_obj)
        
        db.session.commit()
        return render_template('settings.html', settings=settings_obj, success=True)
    
    return render_template('settings.html', settings=settings_obj)


@api_bp.route('/rag/<rag_id>/query', methods=['POST'])
@api_key_required
def query_rag(rag_id):
    rag = Rag.query.get(rag_id)
    if not rag:
        return jsonify({'error': 'RAG não encontrado'}), 404
    
    data = request.get_json()
    if not data or 'query' not in data:
        return jsonify({'error': 'Campo "query" é obrigatório'}), 400
    
    query = data['query']
    top_k = data.get('top_k', 5)
    
    try:
        results = search_rag(rag_id, query, top_k)
        return jsonify({
            'rag_id': rag_id,
            'rag_name': rag.name,
            'query': query,
            'results': results
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_bp.route('/rags', methods=['GET'])
@api_key_required
def list_rags():
    rags = Rag.query.all()
    return jsonify({'rags': [r.to_dict() for r in rags]})
