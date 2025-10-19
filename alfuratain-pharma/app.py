import os
import click
from flask import Flask, render_template, redirect, url_for, flash, request, abort
from werkzeug.utils import secure_filename
from models import db, User, Partner, Post
from forms import LoginForm, PartnerForm, PostForm
from flask_wtf.file import FileRequired, FileAllowed
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_migrate import Migrate

# --- App Initialization ---
app = Flask(__name__)

# --- Configuration ---
app.config['SECRET_KEY'] = 'a-very-secret-and-secure-key'
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(BASE_DIR, 'instance', 'site.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = os.path.join(BASE_DIR, 'static/uploads')
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# --- Extensions Initialization ---
db.init_app(app)
migrate = Migrate(app, db)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message_category = 'info'
login_manager.login_message = "Please log in to access this page."

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

@app.cli.command("create-admin")
@click.argument("username")
@click.argument("password")
def create_admin(username, password):
    if User.query.filter_by(username=username).first():
        print(f"User '{username}' already exists.")
        return
    admin = User(username=username)
    admin.set_password(password)
    db.session.add(admin)
    db.session.commit()
    print(f"Admin user '{username}' created successfully!")

# === Public Routes ===
@app.route('/')
def home():
    featured_partners = Partner.query.limit(4).all()
    latest_posts = Post.query.order_by(Post.date_posted.desc()).limit(3).all()
    return render_template(
        'public/home.html',
        title='Home',
        featured_partners=featured_partners,
        latest_posts=latest_posts
    )

@app.route('/news')
def news():
    all_posts = Post.query.order_by(Post.date_posted.desc()).all()
    return render_template('public/news.html', title='News & Articles', posts=all_posts)

@app.route('/post/<int:post_id>')
def post_detail(post_id):
    post = Post.query.get_or_404(post_id)
    gallery_images = []
    if post.gallery_images:
        gallery_images = post.gallery_images.split(',')
    return render_template('public/post_detail.html', title=post.title, post=post, gallery_images=gallery_images)

@app.route('/about')
def about():
    return render_template('public/about.html', title='About Us')

@app.route('/partners')
def partners():
    all_partners = Partner.query.order_by(Partner.name).all()
    return render_template('public/partners.html', title='Our Partners', partners=all_partners)

@app.route('/contact')
def contact():
    return render_template('public/contact.html', title='Contact Us')


# === Authentication & Admin Routes ===
@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('admin_dashboard'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user and user.check_password(form.password.data):
            login_user(user)
            next_page = request.args.get('next')
            return redirect(next_page or url_for('admin_dashboard'))
        else:
            flash('Login Unsuccessful. Please check username and password.', 'danger')
    return render_template('admin/login.html', title='Admin Login', form=form)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/admin/dashboard')
@login_required
def admin_dashboard():
    return render_template('admin/dashboard.html', title='Admin Dashboard')


# --- Partner CRUD ---
@app.route('/admin/partners')
@login_required
def manage_partners():
    partners = Partner.query.order_by(Partner.name).all()
    return render_template('admin/manage_partners.html', partners=partners, title='Manage Partners')

@app.route('/admin/partners/add', methods=['GET', 'POST'])
@login_required
def add_partner():
    form = PartnerForm()
    if 'logo_image' in request.files:
        form.logo_image.validators = [FileRequired(), FileAllowed(['jpg', 'png', 'jpeg', 'gif'], 'Images only!')]
    if form.validate_on_submit():
        filename = secure_filename(form.logo_image.data.filename)
        form.logo_image.data.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        new_partner = Partner(name=form.name.data, description=form.description.data, website_link=form.website_link.data, logo_image=filename)
        db.session.add(new_partner)
        db.session.commit()
        flash('Partner has been added successfully!', 'success')
        return redirect(url_for('manage_partners'))
    return render_template('admin/add_edit_partner.html', form=form, title='Add New Partner', legend='Add New Partner')

@app.route('/admin/partners/edit/<int:partner_id>', methods=['GET', 'POST'])
@login_required
def edit_partner(partner_id):
    partner = Partner.query.get_or_404(partner_id)
    form = PartnerForm(obj=partner)
    if form.validate_on_submit():
        partner.name = form.name.data
        partner.description = form.description.data
        partner.website_link = form.website_link.data
        if form.logo_image.data:
            filename = secure_filename(form.logo_image.data.filename)
            form.logo_image.data.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            partner.logo_image = filename
        db.session.commit()
        flash('Partner has been updated!', 'success')
        return redirect(url_for('manage_partners'))
    return render_template('admin/add_edit_partner.html', form=form, title='Edit Partner', legend=f'Edit {partner.name}')

@app.route('/admin/partners/delete/<int:partner_id>', methods=['POST'])
@login_required
def delete_partner(partner_id):
    partner = Partner.query.get_or_404(partner_id)
    db.session.delete(partner)
    db.session.commit()
    flash('Partner has been deleted.', 'success')
    return redirect(url_for('manage_partners'))


# --- POSTS CRUD OPERATIONS (UPDATED FOR MULTIPLE IMAGES) ---
@app.route('/admin/posts')
@login_required
def manage_posts():
    posts = Post.query.order_by(Post.date_posted.desc()).all()
    return render_template('admin/manage_posts.html', posts=posts, title="Manage Posts")

@app.route('/admin/posts/add', methods=['GET', 'POST'])
@login_required
def add_post():
    form = PostForm()
    if form.validate_on_submit():
        # Save cover image
        cover_filename = None
        if form.image.data:
            cover_filename = secure_filename(form.image.data.filename)
            form.image.data.save(os.path.join(app.config['UPLOAD_FOLDER'], cover_filename))

        # Save gallery images
        gallery_filenames = []
        if form.gallery.data:
            for file in form.gallery.data:
                if file.filename: # Check if a file was actually uploaded
                    gallery_filename = secure_filename(file.filename)
                    file.save(os.path.join(app.config['UPLOAD_FOLDER'], gallery_filename))
                    gallery_filenames.append(gallery_filename)

        gallery_db_string = ",".join(gallery_filenames) if gallery_filenames else None

        post = Post(title=form.title.data,
                    content=form.content.data,
                    author=current_user,
                    image_file=cover_filename,
                    gallery_images=gallery_db_string)
        db.session.add(post)
        db.session.commit()
        flash('Your post has been created!', 'success')
        return redirect(url_for('manage_posts'))
    return render_template('admin/add_edit_post.html', title='New Post', form=form, legend='New Post')

@app.route('/admin/posts/edit/<int:post_id>', methods=['GET', 'POST'])
@login_required
def edit_post(post_id):
    post = Post.query.get_or_404(post_id)
    if post.author != current_user:
        abort(403)
    form = PostForm()
    if form.validate_on_submit():
        post.title = form.title.data
        post.content = form.content.data

        if form.image.data:
            cover_filename = secure_filename(form.image.data.filename)
            form.image.data.save(os.path.join(app.config['UPLOAD_FOLDER'], cover_filename))
            post.image_file = cover_filename

        if form.gallery.data and form.gallery.data[0].filename != '':
            new_gallery_filenames = []
            for file in form.gallery.data:
                gallery_filename = secure_filename(file.filename)
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], gallery_filename))
                new_gallery_filenames.append(gallery_filename)

            existing_images = post.gallery_images.split(',') if post.gallery_images else []
            all_images = existing_images + new_gallery_filenames
            post.gallery_images = ",".join(all_images)

        db.session.commit()
        flash('Your post has been updated!', 'success')
        return redirect(url_for('manage_posts'))
    elif request.method == 'GET':
        form.title.data = post.title
        form.content.data = post.content
    return render_template('admin/add_edit_post.html', title='Edit Post', form=form, legend='Edit Post')

@app.route('/admin/posts/delete/<int:post_id>', methods=['POST'])
@login_required
def delete_post(post_id):
    post = Post.query.get_or_404(post_id)
    if post.author != current_user:
        abort(403)
    db.session.delete(post)
    db.session.commit()
    flash('Your post has been deleted!', 'success')
    return redirect(url_for('manage_posts'))

