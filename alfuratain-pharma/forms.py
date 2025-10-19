from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, TextAreaField, URLField, MultipleFileField
from flask_wtf.file import FileField, FileAllowed
from wtforms.validators import DataRequired, Length, Optional

class LoginForm(FlaskForm):
    """Admin Login Form"""
    username = StringField('Username', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])
    submit = SubmitField('Log In')

class PartnerForm(FlaskForm):
    """Form for adding or editing a partner"""
    name = StringField('Partner Name', validators=[DataRequired(), Length(min=3, max=100)])
    description = TextAreaField('Description', validators=[Optional()])
    logo_image = FileField(
        'Partner Logo',
        validators=[FileAllowed(['jpg', 'png', 'jpeg', 'gif'], 'Images only!')]
    )
    website_link = URLField('Website URL', validators=[Optional()])
    submit = SubmitField('Save Partner')

class PostForm(FlaskForm):
    """Form for creating or editing a post with multiple images"""
    title = StringField('Title', validators=[DataRequired(), Length(min=5, max=120)])
    content = TextAreaField('Content', validators=[DataRequired()])
    image = FileField('Cover Image', validators=[FileAllowed(['jpg', 'png', 'jpeg', 'gif'], 'Images only!')])
    gallery = MultipleFileField('Additional Gallery Images (Optional)', validators=[FileAllowed(['jpg', 'png', 'jpeg', 'gif'], 'Images only!')])
    submit = SubmitField('Publish Post')

