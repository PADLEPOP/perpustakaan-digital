# =============================================================================
# IMPORTS
# =============================================================================
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from pymongo import MongoClient
from bson.objectid import ObjectId
import os
from datetime import datetime

# =============================================================================
# KONFIGURASI APLIKASI
# =============================================================================
app = Flask(__name__)
app.secret_key = 'kunci_rahasia_perpustakaan_digital_yang_aman'

# Konfigurasi folder untuk upload gambar buku
UPLOAD_FOLDER = 'static/uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# =============================================================================
# KONEKSI DATABASE MONGODB
# =============================================================================
try:
    client = MongoClient('mongodb://localhost:27017/')
    db = client['perpus_db']
    users_collection = db['users']
    books_collection = db['books']
    peminjaman_collection = db['peminjaman']
    # Memastikan koneksi berhasil
    client.server_info()
except Exception as e:
    print(f"Tidak dapat terhubung ke MongoDB: {e}")

# =============================================================================
# FUNGSI BANTU (HELPERS)
# =============================================================================
def is_user_logged_in():
    """Mengecek apakah ada pengguna yang sedang login."""
    return 'username' in session

def get_current_user_role():
    """Mendapatkan role dari pengguna yang sedang login."""
    return session.get('role')

# =============================================================================
# ROUTES UNTUK AUTENTIKASI (LOGIN, REGISTER, LOGOUT)
# =============================================================================
@app.route('/', methods=['GET', 'POST'])
def login():
    """Halaman login untuk semua pengguna."""
    if is_user_logged_in():
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = users_collection.find_one({'username': username})

        if user and check_password_hash(user['password'], password):
            session['username'] = user['username']
            session['role'] = user['role']
            flash('Login berhasil!', 'success')
            return redirect(url_for('dashboard'))
        
        flash('Username atau password salah!', 'error')

    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    """Halaman registrasi untuk pengguna baru."""
    if is_user_logged_in():
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        nama_lengkap = request.form['nama_lengkap']
        tanggal_lahir = request.form['tanggal_lahir']
        gmail = request.form['gmail']

        if users_collection.find_one({'username': username}):
            flash('Username sudah terdaftar, silakan gunakan yang lain.', 'error')
        else:
            hashed_password = generate_password_hash(password)
            users_collection.insert_one({
                'username': username,
                'password': hashed_password,
                'role': 'user',
                'nama_lengkap': nama_lengkap,
                'tanggal_lahir': tanggal_lahir,
                'gmail': gmail
            })
            flash('Registrasi berhasil! Silakan login.', 'success')
            return redirect(url_for('login'))

    return render_template('register.html')

@app.route('/logout')
def logout():
    """Proses logout pengguna."""
    session.clear()
    flash('Anda telah berhasil logout.', 'success')
    return redirect(url_for('login'))

# =============================================================================
# ROUTE DASHBOARD UTAMA
# =============================================================================
@app.route('/dashboard')
def dashboard():
    """Halaman dashboard utama yang mengarahkan berdasarkan role."""
    if not is_user_logged_in():
        return redirect(url_for('login'))

    user_data = users_collection.find_one({'username': session['username']})
    
    if get_current_user_role() == 'admin':
        total_buku = books_collection.count_documents({})
        total_user = users_collection.count_documents({'role': 'user'})
        peminjaman_aktif = peminjaman_collection.count_documents({'status': 'Dipinjam'})
        return render_template(
            'dashboard_admin.html', 
            user=user_data,
            total_buku=total_buku,
            total_user=total_user,
            peminjaman_aktif=peminjaman_aktif
        )
    
    elif get_current_user_role() == 'user':
        total_buku = books_collection.count_documents({})
        pinjaman_user = peminjaman_collection.count_documents({
            'username': session['username'],
            'status': 'Dipinjam'
        })
        return render_template(
            'dashboard_user.html',
            user=user_data,
            jumlah_buku=total_buku,
            jumlah_pinjaman=pinjaman_user
        )
    
    return redirect(url_for('login'))

# =============================================================================
# ROUTES KHUSUS ADMIN
# =============================================================================
@app.route('/admin/buku')
def list_buku():
    """Menampilkan daftar semua buku untuk admin."""
    if get_current_user_role() != 'admin':
        flash('Anda tidak memiliki akses ke halaman ini.', 'error')
        return redirect(url_for('dashboard'))
    
    all_books = books_collection.find()
    return render_template('buku_list.html', books=all_books)

@app.route('/admin/buku/tambah', methods=['GET', 'POST'])
def tambah_buku():
    """Form untuk menambah buku baru."""
    if get_current_user_role() != 'admin':
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        file = request.files.get('gambar')
        filename = ''
        if file and file.filename:
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

        books_collection.insert_one({
            'judul': request.form['judul'],
            'penulis': request.form['penulis'],
            'kategori': request.form['kategori'],
            'stok': int(request.form['stok']),
            'gambar': filename
        })
        flash('Buku berhasil ditambahkan!', 'success')
        return redirect(url_for('list_buku'))

    return render_template('tambah_buku.html', mode='Tambah', buku=None)

@app.route('/admin/buku/edit/<id>', methods=['GET', 'POST'])
def edit_buku(id):
    """Form untuk mengedit buku yang sudah ada."""
    if get_current_user_role() != 'admin':
        return redirect(url_for('dashboard'))

    buku = books_collection.find_one({'_id': ObjectId(id)})
    if not buku:
        flash('Buku tidak ditemukan.', 'error')
        return redirect(url_for('list_buku'))

    if request.method == 'POST':
        update_data = {
            'judul': request.form['judul'],
            'penulis': request.form['penulis'],
            'kategori': request.form['kategori'],
            'stok': int(request.form['stok'])
        }
        file = request.files.get('gambar')
        if file and file.filename:
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            update_data['gambar'] = filename
        
        books_collection.update_one({'_id': ObjectId(id)}, {'$set': update_data})
        flash('Buku berhasil diperbarui!', 'success')
        return redirect(url_for('list_buku'))

    return render_template('tambah_buku.html', mode='Edit', buku=buku)

@app.route('/admin/buku/hapus/<id>')
def hapus_buku(id):
    """Proses untuk menghapus buku."""
    if get_current_user_role() != 'admin':
        return redirect(url_for('dashboard'))
    
    books_collection.delete_one({'_id': ObjectId(id)})
    flash('Buku berhasil dihapus.', 'success')
    return redirect(url_for('list_buku'))

@app.route('/admin/riwayat')
def riwayat_admin():
    """Menampilkan riwayat peminjaman semua pengguna untuk admin."""
    if get_current_user_role() != 'admin':
        return redirect(url_for('dashboard'))
    
    semua_peminjaman = peminjaman_collection.find().sort('tanggal_pinjam', -1)
    return render_template('riwayat_admin.html', riwayat=semua_peminjaman)

@app.route('/admin/kembalikan/<peminjaman_id>')
def konfirmasi_pengembalian(peminjaman_id):
    """Konfirmasi pengembalian buku oleh admin."""
    if get_current_user_role() != 'admin':
        return redirect(url_for('dashboard'))
    
    pinjam = peminjaman_collection.find_one({'_id': ObjectId(peminjaman_id)})

    if pinjam and pinjam.get('status') == 'Dipinjam':
        peminjaman_collection.update_one(
            {'_id': ObjectId(peminjaman_id)},
            {'$set': {
                'status': 'Dikembalikan',
                'tanggal_kembali': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }}
        )
        books_collection.update_one(
            {'_id': pinjam['buku_id']},
            {'$inc': {'stok': 1}}
        )
        flash('Buku telah berhasil dikembalikan.', 'success')
    else:
        flash('Data peminjaman tidak valid atau buku sudah dikembalikan.', 'error')

    return redirect(url_for('riwayat_admin'))

# =============================================================================
# ROUTES KHUSUS USER
# =============================================================================
@app.route('/user/buku', methods=['GET', 'POST'])
def list_buku_user():
    """Menampilkan daftar buku untuk dipinjam oleh user."""
    if get_current_user_role() != 'user':
        return redirect(url_for('dashboard'))

    query = {}
    search_term = ""
    if request.method == 'POST':
        search_term = request.form.get('search_query', '').strip()
        if search_term:
            # Membuat query pencarian case-insensitive di tiga field
            query = {
                "$or": [
                    {"judul": {"$regex": search_term, "$options": "i"}},
                    {"penulis": {"$regex": search_term, "$options": "i"}},
                    {"kategori": {"$regex": search_term, "$options": "i"}},
                ]
            }

    all_books = books_collection.find(query)
    # Mengirimkan search_term kembali ke template agar tetap ada di input box
    return render_template('buku_user_list.html', books=all_books, search_term=search_term)

@app.route('/user/pinjam/<id>')
def pinjam_buku(id):
    """Proses peminjaman buku oleh user."""
    if get_current_user_role() != 'user':
        return redirect(url_for('dashboard'))

    buku = books_collection.find_one({'_id': ObjectId(id)})
    if not buku:
        flash("Buku tidak ditemukan!", "error")
        return redirect(url_for('list_buku_user'))

    if buku['stok'] <= 0:
        flash("Stok buku habis!", "error")
        return redirect(url_for('list_buku_user'))

    books_collection.update_one({'_id': ObjectId(id)}, {'$inc': {'stok': -1}})

    peminjaman_collection.insert_one({
        'username': session['username'],
        'buku_id': buku['_id'],
        'judul_buku': buku['judul'],
        'tanggal_pinjam': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'status': 'Dipinjam'
    })

    flash(f"Buku '{buku['judul']}' berhasil dipinjam!", "success")
    return redirect(url_for('list_buku_user'))

@app.route('/user/riwayat')
def riwayat_user():
    """Menampilkan riwayat peminjaman pribadi user."""
    if get_current_user_role() != 'user':
        return redirect(url_for('dashboard'))

    data_riwayat = peminjaman_collection.find({'username': session['username']}).sort('tanggal_pinjam', -1)
    return render_template('riwayat_user.html', riwayat=data_riwayat)

# =============================================================================
# MENJALANKAN APLIKASI
# =============================================================================
if __name__ == '__main__':
    app.run(debug=True, port=5000)
