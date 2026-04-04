import threading
import uuid
import dotenv
import flask
from flask import flash, render_template, abort, redirect, session, send_file, send_from_directory, request, url_for, jsonify, make_response
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func
import random
import email_free_fast_email
import os
import re
import subprocess
import json
import validators
from werkzeug.security import generate_password_hash, check_password_hash
import secrets
from dotenv import load_dotenv
from werkzeug.utils import secure_filename
from deb import rundub 
import uuid
import time
import json
from threading import Lock
import secrets
import hashlib
import time
from datetime import datetime, timedelta
import json
from flask_migrate import Migrate
from zoneinfo import ZoneInfo
# fix proxy
from werkzeug.middleware.proxy_fix import ProxyFix
load_dotenv()
app = flask.Flask(__name__)

# Load environment variables
dotenv.load_dotenv()
games = {}
games_lock = Lock()
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)
# Configuration
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///users.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.secret_key = os.environ.get("SECRET_KEY", os.urandom(24))
# limit size upload file
app.config["MAX_CONTENT_LENGTH"] = 1000 * 1024 * 1024  # 1000 MB (was labeled as 16 MB in comment)
before_url_captcha = None
# OAuth credentials - should be in environment variables
CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID")
REDIRECT_URI = os.environ.get("REDIRECT_URI", "http://localhost:5000/login/callback")
CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET")

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
USER_INFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"

# Email configuration
EMAIL_USER = os.environ.get("EMAIL_USER", "alidevtopdeveloper@gmail.com")
EMAIL_PASSWORD = os.environ.get("EMAIL_PASSWORD", "flqkpyhzgoepuehq")

BUCKET_NAME = "uploads"

# Upload configuration
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'txt', 'pdf', 'png', 'jpg', 'jpeg', 'gif', "mp4", "mkv", "avi", "mov"}
# Имя cookie для токена верификации
COOKIE_NAME = '__C1Privicy_'
# Время действия токена (30 минут в секундах)
TOKEN_LIFETIME = 10800  # 30 минут

# Хранилище активных сессий капчи (в продакшене использовать Redis)
captcha_sessions = {}
verified_tokens = {}

# Маршруты, которые не требуют проверки капчи
EXEMPT_ROUTES = [
    'show_captcha',
    'init_captcha', 
    'verify_captcha',
    'static',
    '/api/verify-captcha'
]

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Create upload folder if it doesn't exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(os.path.join(UPLOAD_FOLDER, 'screenshots'), exist_ok=True)

# Permissions configuration
premissionsrole = {
    "owner": ["*"],
    "headadmin": ["*"],
    "manger": [
        "sea_requets_for_center_role",
        "accept_or_reject_center_role_request",
        "make_rate_limit",
        "notification_admin_when_user_exceed_rate_limit",
        "see_requets_for_create_course",
        "accept_or_reject_create_course_request",
    ],
    "admin": [
        "see_requets_for_center_role",
        "notification_admin_when_user_exceed_rate_limit",
        "see_requets_for_create_course",
    ],
    "center": [
        "add_test",
        "edit_test",
        "delete_test",
        "add_course",
        "edit_course",
        "delete_course",
        "add_center",
        "edit_center",
        "delete_center",
        "User_premissions",
        "see_requets_for_create_course"
    ],
    "user": [
        "see_centers",
        "see_course",
        "see_olimpyades",
    ]
}

import requests
rooms = {}
rooms_lock = Lock()
db = SQLAlchemy(app)

migrate = Migrate(app, db)
APP_TIMEZONE = "Asia/Tashkent"  # Change to "America/New_York", "Europe/London", etc.

def get_app_timezone():
    """Returns the configured timezone for the application"""
    return ZoneInfo(APP_TIMEZONE)
def get_current_time():
    """Returns current time in app timezone"""
    return datetime.now(get_app_timezone())

# ==================== DATABASE MODELS ====================
class NotifactionRateLimit(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    action = db.Column(db.String(80), nullable=False)
    timestamp = db.Column(db.DateTime, nullable=False, default=get_current_time)
class Promocodes(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)
    description = db.Column(db.Text, nullable=True)
    points = db.Column(db.Integer, nullable=False)
    level = db.Column(db.Integer, nullable=False)
    amoney = db.Column(db.Float, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    active = db.Column(db.Boolean, nullable=False, default=True)
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=True)
    email = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="user")
    center_id = db.Column(db.String(20), nullable=True)
    level = db.Column(db.Integer, nullable=False, default=1)
    points = db.Column(db.Integer, nullable=False, default=0)
    test_completed = db.Column(db.Boolean, nullable=False, default=False)
    course_completed = db.Column(db.Boolean, nullable=False, default=False)
    badges = db.Column(db.String(200), nullable=True)  # Comma-separated badge names
    created_at = db.Column(db.DateTime, nullable=False, default=get_current_time)
    # Password Reset
    reset_token = db.Column(db.String(255), nullable=True)
    reset_token_expiry = db.Column(db.DateTime, nullable=True)
    
    # Email Verification
    email_verified = db.Column(db.Boolean, default=False, nullable=False)
    amoney = db.Column(db.Float, nullable=False, default=0)
    
    # Settings
    language = db.Column(db.String(10), nullable=False, default="en")
    theme = db.Column(db.String(20), nullable=False, default="dark")

class Center(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    location = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=True)
    verified = db.Column(db.Boolean, nullable=False, default=False)
    stars = db.Column(db.Integer, nullable=False, default=0)
    contact_email = db.Column(db.String(80), nullable=True)
    contact_phone = db.Column(db.String(20), nullable=True)
    name_teacher = db.Column(db.String(80), nullable=True)
    site_url = db.Column(db.String(200), nullable=True)
    views = db.Column(db.Integer, nullable=False, default=0)
    follower = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=db.func.current_timestamp())

class Course(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(80), nullable=False)
    description = db.Column(db.Text, nullable=True)
    center_id = db.Column(db.Integer, db.ForeignKey("center.id"), nullable=False)
    center = db.relationship("Center", backref="courses")
    courses_meterial = db.relationship("CourseMaterial", backref="course", lazy=True, cascade="all, delete-orphan")
    cources_files = db.relationship("CourseFile", backref="course", lazy=True, cascade="all, delete-orphan")
    course_tabs = db.relationship("CourseTab", backref="course", lazy=True, cascade="all, delete-orphan")
    course_videos = db.relationship("CourseVideo", backref="course", lazy=True, cascade="all, delete-orphan")
    verified = db.Column(db.Boolean, nullable=False, default=False)
    stars = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=db.func.current_timestamp())
    views = db.Column(db.Integer, nullable=False, default=0)
    status = db.Column(db.String(20), nullable=False, default="pending")
    rejection_reason = db.Column(db.Text, nullable=True)
    category = db.Column(db.String(50), nullable=True)
    level = db.Column(db.String(20), nullable=True)
    duration = db.Column(db.Float, nullable=True)
    price = db.Column(db.Float, nullable=False, default=0)

class CourseMaterial(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(80), nullable=False)
    content = db.Column(db.Text, nullable=True)
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=False)

class CourseFile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(120), nullable=False)
    filepath = db.Column(db.String(200), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=False)
    video_id = db.Column(db.Integer, db.ForeignKey("course_video.id"), nullable=True)
    file_type = db.Column(db.String(50), nullable=True)
    file_size = db.Column(db.Integer, nullable=True)

class CourseTab(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    order = db.Column(db.Integer, nullable=False, default=1)
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=db.func.current_timestamp())

class CourseVideo(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    duration = db.Column(db.Integer, nullable=True)
    video_url = db.Column(db.String(500), nullable=False)
    filename = db.Column(db.String(200), nullable=False)
    file_size = db.Column(db.Integer, nullable=True)
    section = db.Column(db.Integer, nullable=True)
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=db.func.current_timestamp())

class CourseRequest(db.Model):
    """Moderation requests for courses"""
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=False)
    center_id = db.Column(db.Integer, db.ForeignKey("center.id"), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="pending")
    submitted_at = db.Column(db.DateTime, nullable=False, default=db.func.current_timestamp())
    reviewed_at = db.Column(db.DateTime, nullable=True)
    reviewed_by = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    rejection_reason = db.Column(db.Text, nullable=True)
    moderator_notes = db.Column(db.Text, nullable=True)
    
    course = db.relationship("Course", backref="moderation_request", foreign_keys=[course_id], uselist=False)
    center = db.relationship("Center", backref="course_requests", foreign_keys=[center_id])
    reviewer = db.relationship("User", backref="reviewed_courses", foreign_keys=[reviewed_by])

class Test(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(80), nullable=False)
    description = db.Column(db.Text, nullable=True)
    center_id = db.Column(db.Integer, db.ForeignKey("center.id"), nullable=False)
    questions = db.relationship("TestQuestion", backref="test", lazy=True)
    verified = db.Column(db.Boolean, nullable=False, default=False)
    stars = db.Column(db.Integer, nullable=False, default=0)
    views = db.Column(db.Integer, nullable=False, default=0)

class TestQuestion(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    question_text = db.Column(db.Text, nullable=False)
    options = db.Column(db.Text, nullable=False)
    correct_option = db.Column(db.String(80), nullable=False)
    test_id = db.Column(db.Integer, db.ForeignKey("test.id"), nullable=False)
    is_multiple = db.Column(db.Boolean, nullable=False, default=False)  # True if multiple correct answers allowed

class TestRequest(db.Model):
    """Moderation requests for tests"""
    id = db.Column(db.Integer, primary_key=True)
    test_id = db.Column(db.Integer, db.ForeignKey("test.id"), nullable=False)
    center_id = db.Column(db.Integer, db.ForeignKey("center.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="pending")
    submitted_at = db.Column(db.DateTime, nullable=False, default=db.func.current_timestamp())
    reviewed_at = db.Column(db.DateTime, nullable=True)
    reviewed_by = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    rejection_reason = db.Column(db.Text, nullable=True)
    moderator_notes = db.Column(db.Text, nullable=True)
    
    test = db.relationship("Test", backref="moderation_request", foreign_keys=[test_id], uselist=False)
    center = db.relationship("Center", backref="test_requests", foreign_keys=[center_id])
    submitter = db.relationship("User", backref="submitted_tests", foreign_keys=[user_id])
    reviewer = db.relationship("User", backref="reviewed_tests", foreign_keys=[reviewed_by])
class Badges(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    description = db.Column(db.Text, nullable=True)
    image_url = db.Column(db.String(200), nullable=True, default="https://cdn-icons-png.flaticon.com/512/616/616408.png")
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
class Report(db.Model):
    """Reports for tests and courses"""
    id = db.Column(db.Integer, primary_key=True)
    reporter_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    content_type = db.Column(db.String(20), nullable=False)  # 'test' or 'course'
    content_id = db.Column(db.Integer, nullable=False)
    reason = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="open")
    created_at = db.Column(db.DateTime, nullable=False, default=db.func.current_timestamp())
    
    reporter = db.relationship("User", backref="reports")

class TestRating(db.Model):
    """User ratings for tests"""
    id = db.Column(db.Integer, primary_key=True)
    test_id = db.Column(db.Integer, db.ForeignKey("test.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    rating = db.Column(db.Integer, nullable=False)  # 1-5 stars
    review = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=db.func.current_timestamp())
    
    test = db.relationship("Test", backref="ratings")
    user = db.relationship("User", backref="test_ratings")

class Reals(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(80), nullable=False)
    description = db.Column(db.Text, nullable=True)
    video_url = db.Column(db.String(200), nullable=False)
    likes = db.Column(db.Integer, nullable=False, default=0)
    dislikes = db.Column(db.Integer, nullable=False, default=0)
    coments = db.relationship("RealsComment", backref="reals", lazy=True, cascade="all, delete-orphan")
    like_records = db.relationship("RealLike", backref="reals", lazy=True, cascade="all, delete-orphan")
    center_id = db.Column(db.Integer, db.ForeignKey("center.id"), nullable=False)
    center = db.relationship("Center", backref="reals_videos")
    created_at = db.Column(db.DateTime, nullable=False, default=db.func.current_timestamp())
    
class RealLike(db.Model):
    """Track who liked/disliked a reel"""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    reel_id = db.Column(db.Integer, db.ForeignKey("reals.id"), nullable=False)
    like_type = db.Column(db.String(10), nullable=False)  # 'like' or 'dislike'
    created_at = db.Column(db.DateTime, nullable=False, default=db.func.current_timestamp())
    
    user = db.relationship("User", backref="reel_likes")

class RealsComment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    reals_id = db.Column(db.Integer, db.ForeignKey("reals.id"), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=db.func.current_timestamp())
    
    user = db.relationship("User", backref="reel_comments")


class Olympiad(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(80), nullable=False)
    description = db.Column(db.Text, nullable=True)
    date = db.Column(db.DateTime, nullable=False)
    prize = db.Column(db.String(200), nullable=True)
    icon = db.Column(db.String(200), nullable=True)
    status = db.Column(db.String(20), nullable=False, default="upcoming")
    end_time = db.Column(db.DateTime(timezone=True), nullable=True)
    start_time = db.Column(db.DateTime(timezone=True), nullable=True, default=get_current_time)  # Callable, no ()
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=get_current_time)  # Callable, no ()


class Feedback(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    content = db.Column(db.Text, nullable=False)
    likes = db.Column(db.Integer, nullable=False, default=0)
class PaidUserCourse(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    amount = db.Column(db.Integer, nullable=False)
class StatsStaffs(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    action = db.Column(db.String(80), nullable=False)
    howmany = db.Column(db.Integer, nullable=False, default=0)
    userid = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)

class Ticket(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    subject = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="open")

class News(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    tag = db.Column(db.String(50), nullable=True) # e.g., "Update", "Event"
    date_display = db.Column(db.String(50), nullable=True) # For custom display date
    created_at = db.Column(db.DateTime, nullable=False, default=get_current_time)

class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.Text, nullable=False)
    options = db.Column(db.Text, nullable=False)
    correct_answer = db.Column(db.String(80), nullable=False)
    test_id = db.Column(db.Integer, db.ForeignKey("test.id"), nullable=False)

class PendingRequetsForCenterRole(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="center")

class PendingRequetsForCreateCourse(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    name = db.Column(db.String(80), nullable=False)
    location = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    contact_email = db.Column(db.String(200), nullable=False)
    contact_phone = db.Column(db.String(20), nullable=False)
    name_teacher = db.Column(db.String(80), nullable=False)
    site_url = db.Column(db.String(200), nullable=True)

class ViewedPagependingCenter(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    page_name = db.Column(db.String(80), nullable=False)

class CenterFollow(db.Model):
    """Track which users follow which centers"""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    center_id = db.Column(db.Integer, db.ForeignKey("center.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=db.func.current_timestamp())
    
    user = db.relationship("User", backref="followed_centers")
    center = db.relationship("Center", backref="followers")

class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    content = db.Column(db.Text, nullable=False)
    read = db.Column(db.Boolean, nullable=False, default=False)
    type = db.Column(db.String(20), nullable=False, default="info")
    timestamp = db.Column(db.DateTime, nullable=False, default=db.func.current_timestamp())

class RecommendationQuestion(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    userid = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    question_text = db.Column(db.Text, nullable=False)
    options = db.Column(db.Text, nullable=False)
class SupportRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    subject = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="open")  # open, in-progress, resolved, closed
    priority = db.Column(db.String(20), nullable=False, default="medium")  # low, medium, high, urgent
    category = db.Column(db.String(50), nullable=True)  # bug, feature, billing, account, other
    created_at = db.Column(db.DateTime, nullable=False, default=get_current_time)
    updated_at = db.Column(db.DateTime, nullable=False, default=get_current_time, onupdate=get_current_time)
    assigned_to = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)  # Staff member assigned
    
    user = db.relationship("User", foreign_keys=[user_id], backref="support_requests")
    assigned_staff = db.relationship("User", foreign_keys=[assigned_to], backref="assigned_tickets")
    responses = db.relationship("SupportResponse", backref="support_request", cascade="all, delete-orphan")

class SupportResponse(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    support_request_id = db.Column(db.Integer, db.ForeignKey("support_request.id"), nullable=False)
    responder_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    message = db.Column(db.Text, nullable=False)
    is_internal = db.Column(db.Boolean, default=False)  # Internal notes visible only to staff
    created_at = db.Column(db.DateTime, nullable=False, default=get_current_time)
    
    responder = db.relationship("User", backref="support_responses")
class CourseComment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=False)
    video_id = db.Column(db.Integer, db.ForeignKey("course_video.id"), nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    text = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, nullable=False, default=db.func.current_timestamp())
    likes = db.Column(db.Integer, default=0)
    
    user = db.relationship('User', backref='course_comments')
    course = db.relationship('Course', backref='comments')
    video = db.relationship('CourseVideo', backref='comments')

class CourseReview(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    rating = db.Column(db.Integer, nullable=False)  # 1-5
    title = db.Column(db.String(200), nullable=False)
    text = db.Column(db.Text, nullable=False)
    language = db.Column(db.String(10), default="en")  # en, ru, uz, etc
    timestamp = db.Column(db.DateTime, nullable=False, default=db.func.current_timestamp())
    helpful_count = db.Column(db.Integer, default=0)
    
    user = db.relationship('User', backref='course_reviews')
    course = db.relationship('Course', backref='reviews')


# ==================== HELPER FUNCTIONS ====================
import base64
from g4f.client import Client
from g4f.Provider import PollinationsAI  # add more if needed

def explain_image(image_path):
    client = Client()
    
    # Read and encode image once
    with open(image_path, "rb") as f:
        image_data = f.read()
        base64_image = base64.b64encode(image_data).decode("utf-8")
    
    # Common message structure (may need slight tweaks per provider)
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": "Опиши подробно, что на этом фото. на английском языке и если код добавь обяснение и что это."},
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/png;base64,{base64_image}"
                    }
                }
            ]
        }
    ]
    
    # List of providers to try (order matters)
    providers_to_try = [

        (PollinationsAI, "openai"),              # Pollinations may use any model

    ]
    
    for provider, model_name in providers_to_try:
        try:
            print(f"Trying {provider.__name__}...")
            response = client.chat.completions.create(
                model=model_name,
                provider=provider,
                messages=messages
            )
            return response.choices[0].message.content
        except Exception as e:
            print(f"{provider.__name__} failed: {e}")
            continue
    
    return "Все провайдеры не смогли обработать изображение."
def givebadge(user_id, badge_name, badge_description):
    """Helper function to give badge to user"""
    existing_badge = Badges.query.filter_by(name=badge_name, user_id=user_id).first()
    print("Hi")
    if not existing_badge:
        print("Hello")
        new_badge = Badges(name=badge_name, description=badge_description, user_id=user_id, image_url="/static/images/badges/default.png")
        db.session.add(new_badge)
        db.session.commit()
        return True
    print("Hey")
    return False
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS
@app.route("/uploadscreenshot", methods=["POST", "GET"])
def upload_screenshot():
    if "screenshot" not in request.files:
        return jsonify({"error": "No file part"}), 400
    
    file = request.files["screenshot"]
    
    if file.filename == "":
        return jsonify({"error": "No selected file"}), 400
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        save_path = os.path.join(app.config['UPLOAD_FOLDER'],"screenshots", filename)
        file.save(save_path)
        
        # Process the image and get the explanation
        explanation = explain_image(save_path)
        
        # Optionally, delete the uploaded file after processing
        os.remove(save_path)
        
        return jsonify({"explanation": explanation})
    
    return jsonify({"error": "Invalid file type"}), 400
def addpendingrequestforcenterrole(user_id):
    if PendingRequetsForCenterRole.query.filter_by(user_id=user_id).first():
        return
    new_request = PendingRequetsForCenterRole(user_id=user_id)
    db.session.add(new_request)
    db.session.commit()

def hash_password(password):
    """Use werkzeug's secure password hashing"""
    return generate_password_hash(password, method='pbkdf2:sha256')

def verify_password(password, email):
    """Verify password using secure comparison"""
    user = User.query.filter_by(email=email).first()
    if user and check_password_hash(user.password, password):
        return True
    return False

def get_jwt_identity():
    """Mock function to get user identity for rate limiting"""
    return session.get("id")

def get_client_ip():
    if "X-Forwarded-For" in request.headers:
        return request.headers["X-Forwarded-For"].split(",")[0].strip()
    return request.remote_addr

def check_ip_consistency():
    """Verify that the request IP matches the session IP"""
    current_ip = get_client_ip()
    session_ip = session.get("ip_user")
    print(f"User IP: {session_ip}, Request IP: {current_ip}")
    if session_ip != current_ip:
        session.clear()
        return redirect("/login")
    return None

def checkhavecentercurrentuser():
    user = User.query.filter_by(id=session.get("id")).first()
    if user and user.center_id:
        return True
    return False

def get_video_duration(video_path):
    """Get video duration in seconds using ffprobe"""
    try:
        ffprobe_path = os.path.join(os.path.dirname(__file__), 'req', 'ffprobe.exe')
        if not os.path.exists(ffprobe_path):
            # Fallback to system ffprobe
            ffprobe_path = 'ffprobe'
        
        cmd = [
            ffprobe_path,
            '-v', 'error',
            '-show_entries', 'format=duration',
            '-of', 'default=noprint_wrappers=1:nokey=1:noprint_wrappers=1',
            video_path
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode == 0:
            duration = float(result.stdout.strip())
            return int(duration)  # Return duration in seconds
    except Exception as e:
        print(f"Error getting video duration: {e}")
    
    return 0  # Return 0 if duration cannot be determined

def get_info_admin_data():
    json_data = {}
    json_data["users"] = [{
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "center_id": user.center_id,
        "level": user.level,
        "points": user.points,
        "test_completed": user.test_completed,
        "course_completed": user.course_completed,
        "created_at": user.created_at.isoformat() if hasattr(user, 'created_at') and user.created_at else None
    } for user in User.query.all()]
    json_data["tests"] = [{
        "id": test.id,
        "title": test.title,
        "description": test.description,
        "center_id": test.center_id,
        "verified": test.verified,
        "stars": test.stars,
        "views": test.views
    } for test in Test.query.all()]
    json_data["centers"] = [{
        "id": center.id,
        "name": center.name,
        "location": center.location,
        "description": center.description,
        "verified": center.verified,
        "status": "Approved" if center.verified else "Pending",
        "stars": center.stars,
        "contact_email": center.contact_email,
        "contact_phone": center.contact_phone,
        "name_teacher": center.name_teacher,
        "site_url": center.site_url,
        "created_at": center.created_at.isoformat() if hasattr(center, 'created_at') and center.created_at else None
    } for center in Center.query.all()]
    json_data["courses"] = [{
        "id": course.id,
        "title": course.title,
        "description": course.description,
        "center_id": course.center_id,
        "verified": course.verified,
        "status": course.status or "pending",
        "stars": course.stars,
        "views": course.views,
        "created_at": course.created_at.isoformat() if course.created_at else None
    } for course in Course.query.all()]
    json_data["olympiads"] = [{
        "id": olympiad.id,
        "title": olympiad.title,
        "description": olympiad.description,
        "date": olympiad.date.isoformat() if olympiad.date else None,
        "prize": olympiad.prize,
        "icon": olympiad.icon,
        "status": olympiad.status or "upcoming"
    } for olympiad in Olympiad.query.all()]
    json_data["pending_requests"] = [{
        "id": pending_req.id,
        "user_id": pending_req.user_id,
        "role": pending_req.role
    } for pending_req in PendingRequetsForCenterRole.query.all()]
    json_data["course_requests"] = [{
        "id": req.id,
        "user_id": req.user_id,
        "name": req.name,
        "location": req.location
    } for req in PendingRequetsForCreateCourse.query.all()]
    json_data["test_requests"] = [{
        "id": tr.id,
        "test_id": tr.test_id,
        "user_id": tr.user_id,
        "status": tr.status,
        "submitted_at": tr.submitted_at.isoformat() if tr.submitted_at else None
    } for tr in TestRequest.query.all()]
    json_data["notifications"] = [{
        "id": notif.id,
        "content": notif.content,
        "type": notif.type,
        "read": notif.read,
        "timestamp": notif.timestamp.isoformat() if notif.timestamp else None
    } for notif in Notification.query.filter_by(user_id=session.get('id')).all()] if session.get('id') else []
    json_data["news"] = [{
        "id": n.id,
        "title": n.title,
        "content": n.content,
        "tag": n.tag,
        "date": n.created_at.isoformat() 
    } for n in News.query.all()]
    json_data["stats"] = {
        "total_users": User.query.count(),
        "active_users": User.query.filter_by(role="user").count(),
        "blocked_users": 0,
        "admins_count": User.query.filter(User.role.in_(["headadmin", "owner"])).count(),
        "total_centers": Center.query.count(),
        "pending_center_requests": PendingRequetsForCenterRole.query.count(),
        "total_courses": Course.query.count(),
        "total_tests": Test.query.count(),
        "total_olympiads": Olympiad.query.count(),
        "test_attempts": TestRequest.query.count(),
        "enrollments": CourseRequest.query.count(),
        "new_users_30d": User.query.filter(User.created_at >= datetime.utcnow() - timedelta(days=30)).count() if hasattr(User, 'created_at') else 0
    }
    return json_data


# ==================== REDIS & RATE LIMITING ====================

import redis
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from datetime import datetime, timedelta

redis_client = redis.Redis(
    host='127.0.0.1',
    port=7777,
    db=0,
    decode_responses=True
)

limiter = Limiter(
    app=app,
    key_func=lambda: get_jwt_identity() if get_jwt_identity() else get_remote_address(),
    storage_uri="redis://127.0.0.1:7777",
    default_limits=[]
)

def check_rate_limit(user_id, action, max_requests=5, window_seconds=60):
    """
    Check rate limit for user
    
    Args:
        user_id: User ID
        action: Action name (e.g. 'create_product')
        max_requests: Maximum number of requests
        window_seconds: Time window (in seconds)
    
    Returns:
        tuple: (allowed: bool, current_count: int, retry_after: int)
    """
    key = f"rate_limit:{action}:{user_id}"
    notification_key = f"rate_limit_notified:{action}:{user_id}"
    
    try:
        current = redis_client.get(key)
        
        if current is None:
            redis_client.setex(key, window_seconds, 1)
            return True, 1, 0
        
        current_count = int(current)
        
        if current_count >= max_requests:
            if not redis_client.exists(notification_key):
                redis_client.setex(notification_key, 300, 1)
            
            ttl = redis_client.ttl(key)
            return False, current_count, ttl if ttl > 0 else window_seconds
        
        redis_client.incr(key)
        return True, current_count + 1, 0
        
    except Exception as e:
        print(f"Redis error: {e}")
        return True, 0, 0

def rate_limit(max_requests=5, window_seconds=60, action_name=None):
    """Custom rate limit decorator"""
    def decorator(f):
        def wrapped(*args, **kwargs):
            user_id = get_jwt_identity()
            if not user_id:
                return jsonify({
                    'success': False,
                    'message': 'Authentication required'
                }), 401
            
            action = action_name or f.__name__
            allowed, current_count, retry_after = check_rate_limit(
                user_id, action, max_requests, window_seconds
            )
            
            if not allowed:
                return jsonify({
                    'success': False,
                    'message': f'Too many requests! You can send maximum {max_requests} requests in {window_seconds} seconds.',
                    'current_attempts': current_count,
                    'max_attempts': max_requests,
                    'retry_after_seconds': retry_after,
                    'retry_after': str(timedelta(seconds=retry_after))
                }), 429
            
            return f(*args, **kwargs)
        
        wrapped.__name__ = f.__name__
        return wrapped
    return decorator
import g4f
def ai_get_respone(prompt):
    try:
        response = g4f.ChatCompletion.create(
            model="gpt-4",
            messages=[{"role": "user", "content": prompt}],
            stream=True,
        )
        collected = []
        for chunk in response:
            if isinstance(chunk, str):
                collected.append(chunk)
        return "".join(collected)
    except Exception as e:
        return f"[Ошибка при запросе]: {e}"

def api_get_content(content):
    result = {}

    def task():
        result["content"] = ai_get_respone(content)

    thread = threading.Thread(target=task)
    thread.start()
    thread.join()  # ждём результат (иначе вернётся пусто)
    return result.get("content", "[Ошибка: результата нет]")
# ==================== AUTHENTICATION ROUTES ====================
@app.route("/ai/api")
def ai_api():
    message = request.args.get('message')  # Получаем параметр message из URL
    if message:
        response_content = api_get_content(message)
        response = {
            "status": "ok",
            "message_received": response_content
        }
    else:
        response = {
            "status": "error",
            "message": "No 'message' parameter provided"
        }
    return jsonify(response)
@app.route("/profile")
def profile():
    if not session.get("logged_in"):
        return redirect("/login")
    user = User.query.filter_by(id=session["id"]).first()
    return render_template("profile.html", user=user, email=user.email, role=user.role, points=user.points, level=user.level)

@app.route("/settings")
def settings():
    if not session.get("logged_in"):
        return redirect("/login")
    user = User.query.get(session["id"])
    return render_template("settings.html", user=user)

@app.route("/api/save-settings", methods=["POST"])
def save_settings():
    if not session.get("logged_in"):
        return jsonify({"success": False, "message": "Unauthorized"}), 401
    
    data = request.get_json()
    user = User.query.get(session["id"])
    
    if not user:
        return jsonify({"success": False, "message": "User not found"}), 404
    
    # Update fields if provided
    if "name" in data:
        user.name = data["name"].strip()
    if "language" in data:
        user.language = data["language"]
    if "theme" in data:
        user.theme = data["theme"]
        
    try:
        db.session.commit()
        return jsonify({"success": True, "message": "Settings saved successfully"})
    except Exception as e:
        db.session.rollback()
        return jsonify({"success": False, "message": str(e)}), 500

@app.route("/login", methods=["GET", "POST"])
def login():
    if flask.request.method == "POST":
        email = flask.request.form.get("email")
        password = flask.request.form.get("password")
        
        if not email or not password:
            return render_template("login.html", error="Email and password are required")
        
        if verify_password(password, email):
            user = User.query.filter_by(email=email).first()
            session["id"] = user.id
            session["email"] = email
            session["logged_in"] = True
            session["ip_user"] = flask.request.remote_addr
            session["temptokenid"] = secrets.randbelow(900000) + 100000
            session["gmail"] = session['email']
            return redirect(url_for("confirm_email", token=session["temptokenid"]))
        else:
            return render_template("login.html", error="Invalid email or password")
    if session.get("logged_in"):
        return redirect("/")
    return render_template("login.html")

@app.route("/authgoogle")
def authgoogle():
    state = secrets.token_urlsafe(32)
    session["oauth_state"] = state
    
    return redirect(
        f"{GOOGLE_AUTH_URL}"
        f"?client_id={CLIENT_ID}"
        f"&redirect_uri={REDIRECT_URI}"
        f"&response_type=code"
        f"&scope=openid email profile"
        f"&state={state}"
    )



COOKIE_NAME = '__C1Privicy_'
TOKEN_LIFETIME = 1800  # 30 минут

captcha_sessions = {}
verified_tokens = {}

EXEMPT_ROUTES = [
    'show_captcha',
    'init_captcha',
    'verify_captcha',
    'check_token',
    'debug_status',
    'static'
]


def cleanup_old_sessions():
    current_time = time.time()
    expired_sessions = [sid for sid, data in captcha_sessions.items()
                        if current_time - data['created_at'] > 600]
    for sid in expired_sessions:
        del captcha_sessions[sid]

    expired_tokens = [token for token, data in verified_tokens.items()
                      if current_time - data['verified_at'] > TOKEN_LIFETIME]
    for token in expired_tokens:
        del verified_tokens[token]


def is_token_valid():
    cleanup_old_sessions()
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return False
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    if token_hash not in verified_tokens:
        return False
    token_data = verified_tokens[token_hash]
    if time.time() - token_data['verified_at'] > TOKEN_LIFETIME:
        del verified_tokens[token_hash]
        return False
    return True
before_url_captcha=None

@app.before_request
def check_captcha():
    global before_url_captcha
    if request.endpoint in EXEMPT_ROUTES:
        return None
    # Store current URL in both global variable and session
    before_url_captcha = request.path
    session['before_captcha_url'] = request.path
    print(f"Current URL: {before_url_captcha}, Endpoint: {request.endpoint}")
    if not is_token_valid():
        return redirect(url_for('show_captcha'))
    # check logined if logined we check badge if 2 tow 4, ...6, etc multipleaded by 2 we give points 100
    if session.get("logged_in"):
        user = User.query.filter_by(id=session["id"]).first()
        if user:
            # Example logic for checking badge and giving points
            if user.level % 2 == 0:
                user.points += 100
                db.session.commit()
    return None
@app.route("/api/change-my-name", methods=["POST"])
def change_my_name():
    if not session.get("logged_in"):
        return jsonify({"success": False, "message": "Unauthorized"}), 401
    
    new_name = request.json.get("new_name", "").strip()
    
    if not new_name:
        return jsonify({"success": False, "message": "Name cannot be empty"}), 400
    
    user = User.query.filter_by(id=session["id"]).first()
    if not user:
        return jsonify({"success": False, "message": "User not found"}), 404
    
    user.name = new_name
    db.session.commit()
    
    return jsonify({"success": True, "message": "Name updated successfully", "new_name": new_name})
amoney_enabled = True
realmoney = True

@app.route("/pay/course/<int:courseid>", methods=["POST"])
def process_course_payment(courseid):
    if not session.get("logged_in"):
        return jsonify({"success": False, "message": "Not logged in"}), 401
    
    data = request.get_json()
    # If moneytopay is not provided in JSON, use the course price
    money_to_pay = data.get("moneytopay")
    
    user = User.query.filter_by(id=session["id"]).first()
    if not user:
        return jsonify({"success": False, "message": "User not found"}), 404
        
    course = Course.query.get(courseid)
    if not course:
        return jsonify({"success": False, "message": "Course not found"}), 404

    # Check if already purchased
    existing_payment = PaidUserCourse.query.filter_by(user_id=user.id, course_id=courseid).first()
    if existing_payment:
        return jsonify({"success": False, "message": "Course already purchased"})

    if amoney_enabled:
        price = int(money_to_pay) if money_to_pay else int(course.price or 0)
        if user.amoney >= price:
            user.amoney -= price
            
            paidcourse = PaidUserCourse(course_id=courseid, user_id=user.id, amount=price)
            db.session.add(paidcourse)
            db.session.commit()
            
            return jsonify({"success": True, "message": "Payment successful", "new_amoney": user.amoney})
        else:
            return jsonify({"success": False, "message": "Not enough amoney", "new_amoney": user.amoney})
            
    if realmoney:
        return jsonify({"success": False, "message": "Real money payment is not implemented yet", "new_amoney": user.amoney})
@app.route("/pay/amoney/callback")
def pay_amoney_callback():
    # Здесь должна быть логика обработки callback от платежной системы и начисления amoney пользователю
    return jsonify({"success": False, "message": "This Function is Not Implemented", "new_amoney": "?"})
@app.route("/pay/amoney")
def pay_amoney():
    if not session.get("logged_in"):
        return redirect("/login")
    user = User.query.filter_by(id=session["id"]).first()
    if not user:
        return redirect("/login")
    # Здесь должна быть логика оплаты (интеграция с платежной системой)
    return jsonify({"success": False, "message": "This Function is Not Implemented", "new_amoney": "?"})
@app.route("/api/ispromocodevalid", methods=["POST"])
def is_promocode_valid():
    data = request.get_json()
    promocode = data.get("promocode", "").strip()
    
    if not promocode:
        return jsonify({"valid": False, "message": "Promocode cannot be empty"}), 400
    if not session.get("logged_in"):
        return jsonify({"valid": False, "message": "You Don't Authed!"})
    # Example validation logic (replace with actual logic)
    valid_promocodes = Promocodes.query.filter_by(active=True).all()
    valid_promocodes = [p.code for p in valid_promocodes]
    
    if promocode in valid_promocodes:
        # giving prize
        promocode_entry = Promocodes.query.filter_by(code=promocode).first()
        if promocode_entry and promocode_entry.prize_type == "points":
            if session.get("logged_in"):
                user = User.query.filter_by(id=session["id"]).first()
                if user:
                    user.points += promocode_entry.points
                    db.session.commit()
                    user.level += promocode_entry.level  # Example: 100 points = 1 level
                    user.amoney += promocode_entry.amoney
                    # Optionally, mark promocode as used or log the redemption
                    return jsonify({"valid": True, "message": f"Promocode is valid! You've received {promocode_entry.prize_amount} points."})
        return jsonify({"valid": True, "message": "Promocode is valid"})

    else:
        return jsonify({"valid": False, "message": "Invalid promocode"})


@app.route('/captcha')
def show_captcha():
    return render_template('captcha.html')


@app.route('/api/init-captcha', methods=['POST'])
def init_captcha():
    cleanup_old_sessions()
    session_id = secrets.token_urlsafe(32)
    captcha_sessions[session_id] = {
        'created_at': time.time(),
        'verified': False,
        'attempts': 0
    }
    return jsonify({'session_id': session_id, 'status': 'initialized'})


@app.route('/api/verify-captcha', methods=['POST'])
def verify_captcha():
    global before_url_captcha
    before_url_captcha = None
    data = request.get_json()
    session_id = data.get('session_id')

    if not session_id or session_id not in captcha_sessions:
        return jsonify({'error': 'Invalid session'}), 400

    session_data = captcha_sessions[session_id]

    if session_data['attempts'] >= 5:
        return jsonify({'error': 'Too many attempts'}), 429

    session_data['attempts'] += 1

    timing_data = data.get('timing_data', {})
    if timing_data.get('time_on_page', 0) < 1000:
        return jsonify({'verified': False, 'error': 'Too fast'}), 400

    # Генерируем токен
    verification_token = secrets.token_urlsafe(48)
    token_hash = hashlib.sha256(verification_token.encode()).hexdigest()

    verified_tokens[token_hash] = {
        'verified_at': time.time(),
        'session_id': session_id,
        'ip': request.remote_addr,
        'user_agent': request.headers.get('User-Agent', '')
    }
    session_data['verified'] = True

    # Get redirect URL from session or use global before_url_captcha, fallback to '/'
    redirect_url = session.get('before_captcha_url') or before_url_captcha or '/'
    
    # ✅ Редирект прямо из ответа — cookie точно сохранится
    if "favicon.ico" in redirect_url:
        redirect_url = "/"
    response = make_response(redirect(redirect_url))
    response.set_cookie(
        COOKIE_NAME,
        verification_token,
        httponly=True,
        secure=False,       # True для HTTPS в проде
        samesite='Lax',
        max_age=TOKEN_LIFETIME,
        path='/'
    )
    return response


@app.route('/api/check-token', methods=['GET'])
def check_token():
    cleanup_old_sessions()
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return jsonify({'valid': False, 'error': 'No token found'})
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    if token_hash not in verified_tokens:
        return jsonify({'valid': False, 'error': 'Invalid token'})
    token_data = verified_tokens[token_hash]
    time_elapsed = time.time() - token_data['verified_at']
    if time_elapsed > TOKEN_LIFETIME:
        del verified_tokens[token_hash]
        return jsonify({'valid': False, 'error': 'Token expired'})
    return jsonify({
        'valid': True,
        'verified_at': datetime.fromtimestamp(token_data['verified_at']).isoformat(),
        'expires_in': int(TOKEN_LIFETIME - time_elapsed),
        'remaining_minutes': int((TOKEN_LIFETIME - time_elapsed) / 60)
    })


@app.route('/debug/status')
def debug_status():
    token = request.cookies.get(COOKIE_NAME)
    token_hash = hashlib.sha256(token.encode()).hexdigest() if token else None
    return jsonify({
        'cookies_received': dict(request.cookies),
        'token_exists': token is not None,
        'token_in_storage': token_hash in verified_tokens if token_hash else False,
        'verified_tokens_count': len(verified_tokens),
        'captcha_sessions_count': len(captcha_sessions)
    })



@app.route("/login/callback")
def callback():
    state = request.args.get("state")
    if state != session.get("oauth_state"):
        return "Invalid state parameter", 400
    
    code = request.args.get("code")
    if not code:
        return "No authorization code received", 400

    try:
        token_response = requests.post(TOKEN_URL, data={
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": REDIRECT_URI
        }, timeout=10).json()

        access_token = token_response.get("access_token")
        if not access_token:
            return "Failed to obtain access token", 400

        user_info = requests.get(
            USER_INFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10
        ).json()
        
        user = User.query.filter_by(email=user_info.get("email")).first()
        if not user:
            return render_template("register.html", error="User with this email does not exist. Please register first.")
        
        session["logged_in"] = True
        session["id"] = user.id
        session["email"] = user_info["email"]
        session["ip_user"] = flask.request.remote_addr
        if user.role == "center_pending":
            addpendingrequestforcenterrole(user.id)
            return redirect(url_for("index_pending_center"))
        
        session.pop("oauth_state", None)

        return redirect("/")
    except requests.RequestException as e:
        return f"Error during OAuth: {str(e)}", 500
def check_email(email):
    if validators.email(email):
        from email_validator import validate_email, EmailNotValidError
        try:
                # Validate and get the normalized form
            validate_email(email, check_deliverability=True) # Note: check_deliverability may involve network requests
            return True
        except EmailNotValidError as e:
                # print(str(e)) # Optional: print the reason for invalidity
            return False
    else:
        return False
@app.route("/register", methods=["GET", "POST"])
def register():
    if flask.request.method == "POST":
        email = flask.request.form.get("email")
        password = flask.request.form.get("password")
        name = flask.request.form.get("username")
        role = flask.request.form.get("role")
        
        if not email or not password:
            return render_template("register.html", error="Email and password are required")
        
        if len(password) < 8:
            return render_template("register.html", error="Password must be at least 8 characters long")
        
        if User.query.filter_by(email=email).first():
            return render_template("register.html", error="User with this name or this email already exists")
        if User.query.filter_by(name=name).first():
            return render_template("register.html", error="User with this name or this email already exists")
        # check vald the email
        if not check_email(email):
            return render_template("register.html", error="Invalid email address")

        new_user = User(email=email, password=hash_password(password), name=name, role="user")
        db.session.add(new_user)
        if role == "center":
            new_user.role = "center_pending"
        db.session.commit()
        return redirect("/login")
    return render_template("register.html")

@app.route("/confirm/<token>", methods=["GET", "POST"])
def confirm_email(token=None):
    if request.method == "POST":
        confirm_token = request.form.get("token")
        if confirm_token == str(session.get("confirm_token")):
            user = User.query.filter_by(email=session.get("gmail")).first()
            if user:
                session["user_id"] = user.id
                session["logged_in"] = True
                if user.role == "center_pending":
                    addpendingrequestforcenterrole(user.id)
                    return redirect(url_for("index_pending_center"))
                return redirect(url_for("index"))
            flash("User not found", "error")
        else:
            flash("Invalid confirmation code", "error")
    
    session["gmail"] = session.get("email")
    
    if "confirm_token" not in session:
        session["confirm_token"] = secrets.randbelow(900000) + 100000
        
        try:
            email_free_fast_email.send_email_html(
                email_user=EMAIL_USER,
                password_email=EMAIL_PASSWORD,
                to_email=session.get("gmail"),
                server="smtp.gmail.com",
                port=587,
                subject="Verify Email",
                html_text_file=f"""<html><head><meta charset="UTF-8"><title>Verify Email</title>
                <style>body {{background: #f4f4f7;font-family: 'Segoe UI', Arial, sans-serif;}}
                .container {{max-width: 480px;margin: 40px auto;background: #fff;border-radius: 10px;
                box-shadow: 0 2px 8px rgba(0,0,0,0.07);padding: 32px 24px;}}
                .header {{text-align: center;color: #2d3748;margin-bottom: 24px;}}
                .code-box {{background: #f1f5f9;border-radius: 8px;padding: 24px;text-align: center;
                font-size: 2rem;letter-spacing: 6px;color: #2563eb;font-weight: bold;margin: 24px 0;}}
                .info {{color: #475569;text-align: center;margin-bottom: 16px;}}
                .footer {{text-align: center;color: #94a3b8;font-size: 0.9rem;margin-top: 32px;}}</style>
                </head><body><div class="container"><h2 class="header">Verify Email</h2>
                <div class="info">Your verification code: <strong>{session['confirm_token']}</strong></div>
                <div class="code-box">{session['confirm_token']}</div>
                <div class="footer">If you did not request this code, please ignore this email.</div>
                </div></body></html>""",
                text=f"Your verification code: {session['confirm_token']}"
            )
        except Exception as e:
            flash("Failed to send verification email", "error")
            print(f"Email error: {e}")
    
    return render_template("confirm.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


# ==================== ADMIN & MANAGEMENT ROUTES ====================

@app.route("/manger-panel")
def manger_panel():
    if not session.get("logged_in"):
        return redirect("/login")
    user = User.query.filter_by(id=session["id"]).first()
    if user.role == "manger" or user.role == "headadmin" or user.role == "owner":
        return render_template("manger_panel.html", info=get_info_admin_data(), premission=premissionsrole["manger"])
    return redirect("/login")

@app.route("/pending-center")
def index_pending_center():
    if not session.get("logged_in"):
        return redirect("/login")
    user = User.query.filter_by(id=session["id"]).first()
    viewed_page = ViewedPagependingCenter.query.filter_by(user_id=user.id, page_name="pending_center").first()
    if viewed_page:
        return redirect("/")
    if user.role == "center_pending":
        viewed_page = ViewedPagependingCenter(user_id=user.id, page_name="pending_center")
        db.session.add(viewed_page)
        db.session.commit()
        return render_template("pending_center.html", user=user)
    return redirect("/")

@app.route("/recommendationsq", methods=["GET", "POST"])
def recommendationsq():
    if not session.get("logged_in"):
        return redirect("/login")
    if request.method == "POST":
        viewed_page = ViewedPagependingCenter(user_id=session["id"], page_name="recommendationsq")
        db.session.add(viewed_page)
        db.session.commit()
        
        favorite_subject = request.form.get("favorite_subject")
        olympiad = request.form.get("olympiad")
        
        question_text = f"Favorite Subject: {favorite_subject}, Participating in Olympiads: {olympiad}"
        options = str([favorite_subject, olympiad])
        
        recommendation_questions = RecommendationQuestion(
            userid=session["id"], 
            question_text=question_text, 
            options=options
        )
        db.session.add(recommendation_questions)
        db.session.commit()
        return redirect("/")

    user = User.query.filter_by(id=session["id"]).first()
    view_page = ViewedPagependingCenter.query.filter_by(user_id=session["id"], page_name="recommendationsq").first()
    if view_page:
        return redirect("/")
    
    return render_template("recommendation_questions.html", user=user)


# ==================== CENTER MANAGEMENT ROUTES ====================
import secrets
from datetime import datetime, timedelta
from flask import request, render_template, redirect, flash, url_for, session
from werkzeug.security import generate_password_hash
# Assuming you have these imports from your app
# from your_app import app, db, User, EMAIL_USER, EMAIL_PASSWORD
# import email_free_fast_email


@app.route("/forgot_password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email")
        if not email:
            return render_template("forgot_password.html", error="Email is required")
        
        user = User.query.filter_by(email=email).first()
        if not user:
            # Security: Don't reveal if email exists or not
            return render_template("forgot_password.html", 
                                 message="If an account exists with this email, you will receive a password reset link.")
        
        # Generate reset token and expiry time
        reset_token = secrets.token_urlsafe(48)
        user.reset_token = reset_token
        user.reset_token_expiry = datetime.utcnow() + timedelta(hours=1)  # Token valid for 1 hour
        db.session.commit()
        
        # Generate reset link
        reset_link = url_for("reset_password", token=reset_token, _external=True)
        
        # Send email with reset link
        try:
            email_free_fast_email.send_email_html(
                email_user=EMAIL_USER,
                password_email=EMAIL_PASSWORD,
                to_email=email,
                server="smtp.gmail.com",
                port=587,
                subject="Password Reset Request",
                html_text_file=f"""<html>
                <head>
                    <meta charset="UTF-8">
                    <title>Password Reset</title>
                    <style>
                        body {{
                            background: #f4f4f7;
                            font-family: 'Segoe UI', Arial, sans-serif;
                            margin: 0;
                            padding: 0;
                        }}
                        .container {{
                            max-width: 580px;
                            margin: 40px auto;
                            background: #fff;
                            border-radius: 10px;
                            box-shadow: 0 2px 8px rgba(0,0,0,0.07);
                            padding: 40px 32px;
                        }}
                        .header {{
                            text-align: center;
                            color: #2d3748;
                            margin-bottom: 24px;
                        }}
                        .content {{
                            color: #475569;
                            line-height: 1.6;
                            margin-bottom: 24px;
                        }}
                        .button {{
                            display: inline-block;
                            background: #2563eb;
                            color: #ffffff;
                            text-decoration: none;
                            padding: 14px 32px;
                            border-radius: 8px;
                            font-weight: bold;
                            margin: 24px 0;
                        }}
                        .button-container {{
                            text-align: center;
                        }}
                        .link-text {{
                            color: #64748b;
                            font-size: 0.9rem;
                            word-break: break-all;
                            margin-top: 16px;
                        }}
                        .warning {{
                            background: #fef3c7;
                            border-left: 4px solid #f59e0b;
                            padding: 12px 16px;
                            margin: 24px 0;
                            border-radius: 4px;
                            color: #92400e;
                        }}
                        .footer {{
                            text-align: center;
                            color: #94a3b8;
                            font-size: 0.9rem;
                            margin-top: 32px;
                            border-top: 1px solid #e2e8f0;
                            padding-top: 24px;
                        }}
                    </style>
                </head>
                <body>
                    <div class="container">
                        <h2 class="header">Password Reset Request</h2>
                        <div class="content">
                            <p>Hello,</p>
                            <p>We received a request to reset your password. Click the button below to set a new password:</p>
                        </div>
                        <div class="button-container">
                            <a href="{reset_link}" class="button">Reset Password</a>
                        </div>
                        <div class="link-text">
                            Or copy and paste this link into your browser:<br>
                            {reset_link}
                        </div>
                        <div class="warning">
                            ⚠️ This link will expire in 1 hour.
                        </div>
                        <div class="footer">
                            If you did not request a password reset, please ignore this email or contact support if you have concerns.
                        </div>
                    </div>
                </body>
                </html>""",
                text=f"Password Reset Request\n\nClick this link to reset your password: {reset_link}\n\nThis link will expire in 1 hour.\n\nIf you did not request this, please ignore this email."
            )
            print(f"Password reset email sent to {email}")
        except Exception as e:
            print(f"Failed to send email: {e}")
            # Still show success message for security
        
        return render_template("forgot_password.html", 
                             message="If an account exists with this email, you will receive a password reset link.")
    
    return render_template("forgot_password.html")


@app.route("/reset_password/<token>", methods=["GET", "POST"])
def reset_password(token):
    # Verify token exists and is not expired
    user = User.query.filter_by(reset_token=token).first()
    
    if not user:
        flash("Invalid or expired reset token", "error")
        return redirect(url_for("forgot_password"))
    
    # Check if token has expired
    if user.reset_token_expiry and user.reset_token_expiry < datetime.utcnow():
        user.reset_token = None
        user.reset_token_expiry = None
        db.session.commit()
        flash("Reset token has expired. Please request a new one.", "error")
        return redirect(url_for("forgot_password"))
    
    if request.method == "POST":
        new_password = request.form.get("new_password")
        confirm_password = request.form.get("confirm_password")
        
        # Validation
        if not new_password or not confirm_password:
            return render_template("reset_password.html", token=token, 
                                 error="Please fill in all fields")
        
        if new_password != confirm_password:
            return render_template("reset_password.html", token=token, 
                                 error="Passwords do not match")
        
        if len(new_password) < 8:
            return render_template("reset_password.html", token=token, 
                                 error="Password must be at least 8 characters long")
        
        # Update password
        user.password = generate_password_hash(new_password)
        user.reset_token = None
        user.reset_token_expiry = None
        db.session.commit()
        
        # Send confirmation email
        try:
            email_free_fast_email.send_email_html(
                email_user=EMAIL_USER,
                password_email=EMAIL_PASSWORD,
                to_email=user.email,
                server="smtp.gmail.com",
                port=587,
                subject="Password Changed Successfully",
                html_text_file=f"""<html>
                <head>
                    <meta charset="UTF-8">
                    <title>Password Changed</title>
                    <style>
                        body {{
                            background: #f4f4f7;
                            font-family: 'Segoe UI', Arial, sans-serif;
                            margin: 0;
                            padding: 0;
                        }}
                        .container {{
                            max-width: 580px;
                            margin: 40px auto;
                            background: #fff;
                            border-radius: 10px;
                            box-shadow: 0 2px 8px rgba(0,0,0,0.07);
                            padding: 40px 32px;
                        }}
                        .header {{
                            text-align: center;
                            color: #2d3748;
                            margin-bottom: 24px;
                        }}
                        .success-icon {{
                            text-align: center;
                            font-size: 3rem;
                            color: #10b981;
                            margin-bottom: 16px;
                        }}
                        .content {{
                            color: #475569;
                            line-height: 1.6;
                            margin-bottom: 24px;
                        }}
                        .warning {{
                            background: #fef3c7;
                            border-left: 4px solid #f59e0b;
                            padding: 12px 16px;
                            margin: 24px 0;
                            border-radius: 4px;
                            color: #92400e;
                        }}
                        .footer {{
                            text-align: center;
                            color: #94a3b8;
                            font-size: 0.9rem;
                            margin-top: 32px;
                            border-top: 1px solid #e2e8f0;
                            padding-top: 24px;
                        }}
                    </style>
                </head>
                <body>
                    <div class="container">
                        <div class="success-icon">✓</div>
                        <h2 class="header">Password Changed Successfully</h2>
                        <div class="content">
                            <p>Your password has been changed successfully.</p>
                            <p>You can now log in with your new password.</p>
                        </div>
                        <div class="warning">
                            ⚠️ If you did not make this change, please contact our support team immediately.
                        </div>
                        <div class="footer">
                            This is an automated message. Please do not reply to this email.
                        </div>
                    </div>
                </body>
                </html>""",
                text="Password Changed Successfully\n\nYour password has been changed successfully. You can now log in with your new password.\n\nIf you did not make this change, please contact our support team immediately."
            )
        except Exception as e:
            print(f"Failed to send confirmation email: {e}")
        
        flash("Password reset successfully! You can now log in.", "success")
        return redirect(url_for("login"))
    
    return render_template("reset_password.html", token=token)


@app.route("/verify_email", methods=["GET", "POST"])
def verify_email():
    """Email verification endpoint"""
    if request.method == "POST":
        verification_code = request.form.get("verification_code")
        
        if not verification_code:
            return render_template("verify_email.html", error="Please enter the verification code")
        
        # Check if code matches session
        if session.get("confirm_token") != verification_code:
            return render_template("verify_email.html", error="Invalid verification code")
        
        # Check if code has expired (optional - add expiry to session)
        if session.get("confirm_token_expiry"):
            if datetime.fromisoformat(session["confirm_token_expiry"]) < datetime.utcnow():
                session.pop("confirm_token", None)
                session.pop("confirm_token_expiry", None)
                return render_template("verify_email.html", 
                                     error="Verification code has expired. Please request a new one.")
        
        # Mark email as verified
        email = session.get("gmail")
        if email:
            user = User.query.filter_by(email=email).first()
            if user:
                user.email_verified = True
                db.session.commit()
        
        # Clear verification data from session
        session.pop("confirm_token", None)
        session.pop("confirm_token_expiry", None)
        
        flash("Email verified successfully!", "success")
        return redirect(url_for("dashboard"))  # or wherever you want to redirect
    
    return render_template("verify_email.html")


@app.route("/resend_verification", methods=["POST"])
def resend_verification():
    """Resend verification email"""
    email = session.get("gmail")
    
    if not email:
        flash("No email found in session", "error")
        return redirect(url_for("login"))
    
    # Generate new verification code
    verification_code = secrets.token_hex(3).upper()  # 6-character code
    session["confirm_token"] = verification_code
    session["confirm_token_expiry"] = (datetime.utcnow() + timedelta(minutes=15)).isoformat()
    
    try:
        email_free_fast_email.send_email_html(
            email_user=EMAIL_USER,
            password_email=EMAIL_PASSWORD,
            to_email=email,
            server="smtp.gmail.com",
            port=587,
            subject="Verify Email",
            html_text_file=f"""<html>
            <head>
                <meta charset="UTF-8">
                <title>Verify Email</title>
                <style>
                    body {{
                        background: #f4f4f7;
                        font-family: 'Segoe UI', Arial, sans-serif;
                        margin: 0;
                        padding: 0;
                    }}
                    .container {{
                        max-width: 480px;
                        margin: 40px auto;
                        background: #fff;
                        border-radius: 10px;
                        box-shadow: 0 2px 8px rgba(0,0,0,0.07);
                        padding: 32px 24px;
                    }}
                    .header {{
                        text-align: center;
                        color: #2d3748;
                        margin-bottom: 24px;
                    }}
                    .code-box {{
                        background: #f1f5f9;
                        border-radius: 8px;
                        padding: 24px;
                        text-align: center;
                        font-size: 2rem;
                        letter-spacing: 6px;
                        color: #2563eb;
                        font-weight: bold;
                        margin: 24px 0;
                    }}
                    .info {{
                        color: #475569;
                        text-align: center;
                        margin-bottom: 16px;
                    }}
                    .warning {{
                        background: #fef3c7;
                        border-left: 4px solid #f59e0b;
                        padding: 12px 16px;
                        margin: 24px 0;
                        border-radius: 4px;
                        color: #92400e;
                        font-size: 0.9rem;
                    }}
                    .footer {{
                        text-align: center;
                        color: #94a3b8;
                        font-size: 0.9rem;
                        margin-top: 32px;
                    }}
                </style>
            </head>
            <body>
                <div class="container">
                    <h2 class="header">Verify Your Email</h2>
                    <div class="info">
                        Enter this verification code to confirm your email address:
                    </div>
                    <div class="code-box">{verification_code}</div>
                    <div class="warning">
                        ⚠️ This code will expire in 15 minutes.
                    </div>
                    <div class="footer">
                        If you did not request this code, please ignore this email.
                    </div>
                </div>
            </body>
            </html>""",
            text=f"Your verification code: {verification_code}\n\nThis code will expire in 15 minutes.\n\nIf you did not request this code, please ignore this email."
        )
        flash("Verification email sent!", "success")
    except Exception as e:
        print(f"Failed to send verification email: {e}")
        flash("Failed to send verification email. Please try again.", "error")
    
    return redirect(url_for("verify_email"))
@app.route("/createcenter")
def create_center():
    if session.get("logged_in"):
        ip_check = check_ip_consistency()
        if ip_check:
            return ip_check
        user = User.query.filter_by(id=session["id"]).first()
        center = Center.query.filter_by(id=user.center_id).first() if user.center_id else None
        if center:
            return redirect("/mycenter")
        if user.role in ["admin", "manger", "headadmin", "center", "owner"]:
            return render_template("CreateCenter.html", user=user.name, role=user.role, email=user.email)
    return redirect("/login")

@app.route("/mycenter")
def my_center():
    if session.get("logged_in"):
        ip_check = check_ip_consistency()
        if ip_check:
            return ip_check
        user = User.query.filter_by(id=session["id"]).first()
        if user.role in ["manger", "headadmin", "center", "owner"]:
            center1 = Center.query.filter_by(id=user.center_id).first()
            nameteacher = center1.name_teacher if center1 and center1.name_teacher else "N/A"
            pending_request = PendingRequetsForCreateCourse.query.filter_by(user_id=user.id).first()
            if pending_request:
                return render_template("pending_center_creatr.html", user=user, pending_request=pending_request)
            return render_template("my_center.html", user=user.name, role=user.role, email=user.email, nameteacher=nameteacher, center=center1)
    return redirect("/login")

@app.route("/api/new-center", methods=["POST"])
def new_center1():
    if not session.get("logged_in"):
        return jsonify({"error": "Authentication required"}), 401
    
    ip_check = check_ip_consistency()
    if ip_check:
        return ip_check
    
    user = User.query.filter_by(id=session["id"]).first()
    if not user or user.role not in ["admin", "manger", "headadmin", "owner", "center"]:
        return jsonify({"error": "You do not have permission to create a center"}), 403
    
    data = request.get_json()
    if not data:
        return jsonify({"error": "Invalid JSON in request body"}), 400
    
    name = data.get("name")
    location = data.get("location")
    
    if not name or not location:
        return jsonify({"error": "Name and location are required"}), 400
    
    pending_request = PendingRequetsForCreateCourse(
        user_id=session["id"],
        name=name,
        location=location,
        description=data.get("description"),
        contact_email=data.get("contact_email"),
        contact_phone=data.get("contact_phone"),
        name_teacher=data.get("name_teacher"),
        site_url=data.get("site_url")
    )
    db.session.add(pending_request)
    db.session.commit()
    return jsonify({"message": "Center creation request submitted"}), 201

@app.route("/api/get-requests-for-new-center")
def get_requests_for_new_center():
    if session.get("logged_in"):
        ip_check = check_ip_consistency()
        if ip_check:
            return ip_check
        user = User.query.filter_by(id=session["id"]).first()
        if user and user.role in ["admin", "manger", "headadmin", "owner"]:
            pending_requests = PendingRequetsForCreateCourse.query.all()
            result = []
            for req in pending_requests:
                req_user = User.query.filter_by(id=req.user_id).first()
                if req_user:
                    result.append({
                        "id": req.id,
                        "user_id": req.user_id,
                        "name": req.name,
                        "location": req.location,
                        "description": req.description,
                        "contact_email": req.contact_email,
                        "contact_phone": req.contact_phone,
                        "name_teacher": req.name_teacher,
                        "site_url": req.site_url,
                        "user_email": req_user.email,
                        "user_name": req_user.name
                    })
            return jsonify(result)
    return redirect("/login")

@app.route("/api/approve-new-center", methods=["POST"])
def approve_new_center():
    if not session.get("logged_in"):
        return jsonify({"error": "Authentication required"}), 401

    user = User.query.filter_by(id=session.get("id")).first()
    if not user:
        return jsonify({"error": "User not found"}), 404

    if user.role not in ["admin", "manger", "headadmin", "owner"]:
        return jsonify({"error": "Insufficient permissions"}), 403

    data = request.get_json()
    if not data:
        return jsonify({"error": "Invalid JSON in request body"}), 400

    req_id = data.get("id")
    if not req_id:
        return jsonify({"error": "Request ID is required"}), 400

    pending_request = PendingRequetsForCreateCourse.query.filter_by(id=req_id).first()
    if not pending_request:
        return jsonify({"error": "Pending request not found"}), 404

    name = pending_request.name
    location = pending_request.location
    description = pending_request.description
    contact_email = pending_request.contact_email
    contact_phone = pending_request.contact_phone
    name_teacher = pending_request.name_teacher
    site_url = pending_request.site_url
    owner_user_id = pending_request.user_id
    verified = True

    if not name or not location:
        return jsonify({"error": "Name and location are required"}), 400

    existing_center = Center.query.filter_by(name=name).first()
    if existing_center:
        return jsonify({"error": "A center with this name already exists"}), 409

    center_obj = Center(
        name=name,
        location=location,
        description=description,
        contact_email=contact_email,
        contact_phone=contact_phone,
        name_teacher=name_teacher,
        site_url=site_url,
        verified=verified
    )
    db.session.add(center_obj)
    db.session.flush()

    owner = User.query.filter_by(id=owner_user_id).first()
    if owner:
        owner.center_id = center_obj.id

    db.session.delete(pending_request)
    db.session.commit()
    
    notification_content = f"Your center '{center_obj.name}' has been approved and created successfully."
    new_notification = Notification(user_id=owner_user_id, content=notification_content, read=False, type="success", timestamp=datetime.utcnow())
    db.session.add(new_notification)
    
    existing_stats = StatsStaffs.query.filter_by(action="approve_center", userid=user.id).first()
    if existing_stats:
        existing_stats.howmany += 1
    else:
        new_stats = StatsStaffs(action="approve_center", howmany=1, userid=user.id)
        db.session.add(new_stats)
    db.session.commit()
    #
    return jsonify({"message": "Center added successfully", "center_id": center_obj.id}), 201

@app.route("/api/reject-new-center", methods=["POST"])
def reject_new_center():
    if session.get("logged_in"):
        ip_check = check_ip_consistency()
        if ip_check:
            return ip_check
        user = User.query.filter_by(id=session["id"]).first()
        if user and user.role in ["admin", "manger", "headadmin", "owner"]:
            data = request.get_json()
            if not data or "id" not in data:
                return jsonify({"error": "Request ID is required"}), 400

            pending_request = PendingRequetsForCreateCourse.query.filter_by(id=data["id"]).first()
            if not pending_request:
                return jsonify({"error": "Pending request not found"}), 404

            db.session.delete(pending_request)
            db.session.commit()
            
            new_notification = Notification( 
                user_id=pending_request.user_id,
                content="Your center creation request has been rejected. You can try again later or contact support for more information.",
                read=False,
                type="error",
                timestamp=datetime.utcnow()
            )   
            db.session.add(new_notification)
            db.session.commit()
            
            existing_stats = StatsStaffs.query.filter_by(action="reject_center_creation", userid=user.id).first()
            if existing_stats:
                existing_stats.howmany += 1
            else:
                new_stats = StatsStaffs(action="reject_center_creation", howmany=1, userid=user.id)
                db.session.add(new_stats)
            db.session.commit()
            
            return jsonify({"message": "Center creation request rejected"})
    return redirect("/login")

@app.route("/api/changecenter/<int:center_id>", methods=["POST"])
@rate_limit(max_requests=10, window_seconds=60, action_name='change_center')
def change_center(center_id):
    if checkhavecentercurrentuser() == False:
        return jsonify({"error": "Only centers can edit centers"}), 403
    
    getcurrentuser_center_id = User.query.filter_by(id=session.get("id")).first().center_id
    if getcurrentuser_center_id != center_id:
        return jsonify({"error": "You can only edit your own center"}), 403
    
    data = request.get_json()
    center = Center.query.get(center_id)
    if not center:
        return jsonify({"error": "Center not found"}), 404
    
    center.name = data.get("name", center.name)
    center.location = data.get("location", center.location)
    center.description = data.get("description", center.description)
    center.contact_email = data.get("contact_email", center.contact_email)
    center.contact_phone = data.get("contact_phone", center.contact_phone)
    center.name_teacher = data.get("name_teacher", center.name_teacher)
    center.site_url = data.get("site_url", center.site_url)
    db.session.commit()
    return jsonify({"message": "Center updated successfully"}), 200


# ==================== PENDING CENTER ROLE REQUESTS ====================

@app.route("/api/get-pending-center-requests")
def get_pending_center_requests():
    if session.get("logged_in"):
        ip_check = check_ip_consistency()
        if ip_check:
            return ip_check
        user = User.query.filter_by(id=session["id"]).first()
        if user and user.role in ["admin", "manger", "headadmin", "owner"]:
            pending_requests = PendingRequetsForCenterRole.query.all()
            result = []
            for req in pending_requests:
                req_user = User.query.filter_by(id=req.user_id).first()
                if req_user:
                    result.append({
                        "id": req.id,
                        "user_id": req.user_id,
                        "role": req.role,
                        "user_email": req_user.email,
                        "user_name": req_user.name
                    })
            return jsonify(result)
    return redirect("/login")

@app.route("/api/givecenterrole/<int:request_id>", methods=["POST", "GET"])
def accept_center_role(request_id):
    if session.get("logged_in"):
        ip_check = check_ip_consistency()
        if ip_check:
            return ip_check
        user = User.query.filter_by(id=session["id"]).first()
        if user and user.role in ["admin", "manger", "headadmin", "owner"]:
            pending_request = PendingRequetsForCenterRole.query.get(request_id)
            if pending_request:
                user_to_update = User.query.get(pending_request.user_id)
                if user_to_update:
                    user_to_update.role = "center"
                    db.session.delete(pending_request)
                    db.session.commit()
                    
                    new_notification = Notification(
                        user_id=user_to_update.id,
                        content="Your request for center role has been accepted. You can now create and manage your center.",
                        read=False,
                        type="success",
                        timestamp=datetime.utcnow()
                    )
                    db.session.add(new_notification)
                    db.session.commit()
                    
                    existing_stats = StatsStaffs.query.filter_by(action="accept_center_role", userid=user_to_update.id).first()
                    if existing_stats:
                        existing_stats.howmany += 1
                    else:
                        new_stats = StatsStaffs(action="accept_center_role", howmany=1, userid=user_to_update.id)
                        db.session.add(new_stats)
                    db.session.commit()

                    return jsonify({"message": "Center role accepted"})
                return jsonify({"error": "User not found"}), 404
            return jsonify({"error": "Request not found"}), 404
    return redirect("/login")

@app.route("/api/rejectrolecenter/<int:request_id>", methods=["POST"])
def reject_center_role(request_id):
    if session.get("logged_in"):
        ip_check = check_ip_consistency()
        if ip_check:
            return ip_check
        user = User.query.filter_by(id=session["id"]).first()
        if user.role in ["admin", "manger", "headadmin", "owner"]:
            pending_request = PendingRequetsForCenterRole.query.get(request_id)
            if pending_request:
                db.session.delete(pending_request)
                db.session.commit()
                
                new_notification = Notification(
                    user_id=pending_request.user_id,
                    content="Your request for center role has been rejected. You can try again later or contact support for more information.",
                    read=False,
                    type="error",
                    timestamp=datetime.utcnow()
                )
                db.session.add(new_notification)
                db.session.commit()
                
                existing_stats = StatsStaffs.query.filter_by(action="reject_center_role", userid=pending_request.user_id).first()
                if existing_stats:
                    existing_stats.howmany += 1
                else:
                    new_stats = StatsStaffs(action="reject_center_role", howmany=1, userid=pending_request.user_id)
                    db.session.add(new_stats)
                db.session.commit()
                
                return jsonify({"message": "Center role rejected"})
            return jsonify({"error": "Request not found"}), 404
    return redirect("/login")


# ==================== NOTIFICATION ROUTES ====================

@app.route("/notifications")
def notifications(): 
    if session.get("logged_in"):
        ip_check = check_ip_consistency()
        if ip_check:
            return ip_check
        user = User.query.filter_by(id=session["id"]).first()
        notifications = Notification.query.filter_by(user_id=session["id"]).all()
        return render_template("notifications.html", user=user.name, role=user.role, email=user.email, notifications=notifications)
    return redirect("/login")

@app.route("/api/get-notifications")
def get_notifications():
    if session.get("logged_in"):
        ip_check = check_ip_consistency()
        if ip_check:
            return ip_check
        notifications = Notification.query.filter_by(user_id=session["id"]).all()
        result = []
        for notification in notifications:
            result.append({
                "id": notification.id,
                "content": notification.content,
                "read": notification.read,
                "type": notification.type,
                "timestamp": notification.timestamp
            })
        return jsonify(result)
    return redirect("/login")

@app.route("/api/add-notification", methods=["POST"])
def add_notification():
    if session.get("logged_in"):
        ip_check = check_ip_consistency()
        if ip_check:
            return ip_check
        if not session.get("id"):
            return jsonify({"error": "User ID not found in session"}), 400
        data = request.get_json()
        content = data.get("content")
        if not content:
            return jsonify({"error": "Content is required"}), 400
        new_notification = Notification(user_id=session["id"], content=content, read=False, type=data.get("type", "general"), timestamp=datetime.utcnow())
        db.session.add(new_notification)
        db.session.commit()
        return jsonify({"message": "Notification added"})
    return redirect("/login")

@app.route("/api/add-notification-foranotheruser", methods=["POST"])
def add_notification_for_another_user():
    if session.get("logged_in"):
        ip_check = check_ip_consistency()
        if ip_check:
            return ip_check
        user = User.query.filter_by(id=session["id"]).first()
        if user and user.role in ["admin", "manger", "headadmin", "owner"]:
            data = request.get_json()
            user_id = data.get("user_id")
            content = data.get("content")
            if not user_id or not content:
                return jsonify({"error": "user_id and content are required"}), 400
            new_notification = Notification(user_id=user_id, content=content, read=False, type=data.get("type", "general"), timestamp=datetime.utcnow())
            db.session.add(new_notification)
            db.session.commit()
            return jsonify({"message": "Notification added for another user"})
    return redirect("/login")


# ==================== COURSE MANAGEMENT ROUTES ====================

@app.route("/api/get-courses")
def get_courses():
    courses = Course.query.all()
    return jsonify([{
        "id": c.id,
        "name": c.title,  # FIX: Changed from c.name to c.title
        "description": c.description,
        "center_id": c.center_id
    } for c in courses])

@app.route("/api/getrecommendationsforuser")
def get_recommendations_for_user():
    if not session.get("logged_in"):
        return jsonify({"error": "Authentication required"}), 401
    user_id = session.get("id")
    recommendations = RecommendationQuestion.query.filter_by(userid=user_id).all()
    return jsonify([{
        "id": r.id,
        "question_text": r.question_text,
        "options": eval(r.options)
    } for r in recommendations])

@app.route("/api/new-course", methods=["POST"])
@rate_limit(max_requests=10, window_seconds=60, action_name='new_course')
def new_course():
    if checkhavecentercurrentuser() == False:
        return jsonify({"error": "Only centers can add new courses"}), 403
    data = request.get_json()
    title = data.get("title")
    description = data.get("description")
    center_id = data.get("center_id")
    
    if not title or not center_id:
        return jsonify({"error": "Title and center ID are required"}), 400
    
    new_course = Course(
        title=title,
        description=description,
        center_id=center_id
    )
    
    materials = data.get("materials", [])
    for material in materials:
        new_material = CourseMaterial(
            title=material["title"],
            description=material["description"],
            course_id=new_course.id,
            content=material.get("content", "")
        )
        db.session.add(new_material)
    
    files = data.get("files", [])
    for file in files:
        new_file = CourseFile(
            filename=file["name"],  # FIX: Changed from name to filename
            filepath=file["path"],  # FIX: Changed from path to filepath
            course_id=new_course.id
        )
        db.session.add(new_file)
    
    db.session.add(new_course)
    db.session.commit()
    
    return jsonify({"message": "Course added successfully", "course_id": new_course.id}), 201

@app.route("/api/changecourse/<int:course_id>", methods=["POST"])
@rate_limit(max_requests=10, window_seconds=60, action_name='change_course')
def change_course(course_id):
    if checkhavecentercurrentuser() == False:
        return jsonify({"error": "Only centers can edit courses"}), 403
    
    getcurrentuser_center_id = User.query.filter_by(id=session.get("id")).first().center_id
    course = Course.query.filter_by(id=course_id).first()
    if not course:
        return jsonify({"error": "Course not found"}), 404
    
    getcource_center_id = course.center_id
    if getcurrentuser_center_id != getcource_center_id:
        return jsonify({"error": "You can only edit courses from your center"}), 403
    
    data = request.get_json()
    course.title = data.get("title", course.title)
    course.description = data.get("description", course.description)
    course.center_id = data.get("center_id", course.center_id)
    db.session.commit()
    return jsonify({"message": "Course updated successfully"}), 200

@app.route("/api/deletecourse/<int:course_id>", methods=["DELETE"])
@rate_limit(max_requests=10, window_seconds=60, action_name='deletecourse')
def delete_course(course_id):
    if checkhavecentercurrentuser() == False:
        return jsonify({"error": "Only centers can delete courses"}), 403
    
    getcurrentuser_center_id = User.query.filter_by(id=session.get("id")).first().center_id
    course = Course.query.filter_by(id=course_id).first()
    if not course:
        return jsonify({"error": "Course not found"}), 404
    
    getcource_center_id = course.center_id
    if getcurrentuser_center_id != getcource_center_id:
        return jsonify({"error": "You can only delete courses from your center"}), 403
    
    db.session.delete(course)
    db.session.commit()
    return jsonify({"message": "Course deleted successfully"}), 200

@app.route("/api/get-pending-course-requests")
def get_pending_course_requests():
    if session.get("logged_in"):
        ip_check = check_ip_consistency()
        if ip_check:
            return ip_check
        user = User.query.filter_by(id=session["id"]).first()
        if user and user.role in ["admin", "manger", "headadmin", "owner"]:
            pending_courses = Course.query.filter_by(verified=False).all()
            result = []
            for course in pending_courses:
                center_name = course.center.name if course.center else "Unknown"
                result.append({
                    "course_id": course.id,
                    "id": course.id,
                    "title": course.title,
                    "description": course.description,
                    "center_id": course.center_id,
                    "center_name": center_name,
                    "verified": course.verified,
                    "status": course.status,
                    "category": course.category,
                    "level": course.level
                })
            return jsonify(result)
    return redirect("/login")

@app.route("/api/approve_course_creation", methods=["POST"])
@rate_limit(max_requests=20, window_seconds=60, action_name='approve_course')
def approve_course_creation():
    if not session.get("logged_in"):
        return jsonify({"error": "Not authenticated"}), 401
    
    ip_check = check_ip_consistency()
    if ip_check:
        return ip_check
    
    data = request.json or {}
    course_id = data.get("course_id")
    
    if not course_id:
        return jsonify({"error": "course_id is required"}), 400
    
    user = User.query.filter_by(id=session["id"]).first()
    user_permissions = premissionsrole.get(user.role, [])
    # Lines 2372-2374 - FIXED

    if user.role not in ["headadmin", "owner", "manger"]:
        return jsonify({"error": "Don't Have Permission"}), 400
    
    course = Course.query.get(course_id)
    if not course:
        return jsonify({"error": "Course not found"}), 404
    
    if course.status != "pending":
        return jsonify({"error": "Course is no longer pending"}), 400
    
    try:
        course.verified = True
        course.status = "approved"
        
        course_request = CourseRequest.query.filter_by(course_id=course_id).first()
        if course_request:
            course_request.status = "approved"
            course_request.reviewed_at = db.func.current_timestamp()
            course_request.reviewed_by = user.id
            course_request.moderator_notes = data.get("notes")
        
        center_user = User.query.filter_by(center_id=course.center_id).first()
        if center_user:
            notification = Notification(
                user_id=center_user.id,
                content=f"✅ Your course '{course.title}' has been approved and is now live!",
                read=False,
                type="success",
                timestamp=datetime.utcnow()
            )
            db.session.add(notification)
        
        existing_stats = StatsStaffs.query.filter_by(action="approve_course", userid=user.id).first()
        if existing_stats:
            existing_stats.howmany += 1
        else:
            new_stats = StatsStaffs(action="approve_course", howmany=1, userid=user.id)
            db.session.add(new_stats)
        
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": "Course approved and published successfully",
            "course_id": course.id
        })
    
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500
@app.route("/api/changestatusticket/<int:id>")
@rate_limit(max_requests=20, window_seconds=60, action_name='change_ticket_status')
def change_status_ticket(id):
    if not session.get("logged_in"):
        return jsonify({"error": "Not authenticated"}), 401
    
    ip_check = check_ip_consistency()
    if ip_check:
        return ip_check
    
    user = User.query.filter_by(id=session["id"]).first()
    if user.role not in ["admin", "manger", "headadmin", "owner"]:
        return jsonify({"error": "Don't Have Permission"}), 400
    
    ticket = SupportRequest.query.get(id)
    if not ticket:
        return jsonify({"error": "Ticket not found"}), 404
    
    try:
        if ticket.status == "open":
            ticket.status = "closed"
            message = "Ticket closed successfully"
        else:
            ticket.status = "open"
            message = "Ticket reopened successfully"
        
        db.session.commit()
        return jsonify({"success": True, "message": message})
    
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500
@app.route("/api/reject_course_creation", methods=["POST"])
@rate_limit(max_requests=20, window_seconds=60, action_name='reject_course')
def reject_course_creation():
    if not session.get("logged_in"):
        return jsonify({"error": "Not authenticated"}), 401
    
    ip_check = check_ip_consistency()
    if ip_check:
        return ip_check
    
    user = User.query.filter_by(id=session["id"]).first()
    user_permissions = premissionsrole.get(user.role, [])
    if "*" not in user_permissions and "accept_or_reject_create_course_request" not in user_permissions:
        return jsonify({"error": "Unauthorized"}), 403
    
    data = request.json or {}
    course_id = data.get("course_id")
    reason = data.get("reason")
    
    if not course_id:
        return jsonify({"error": "course_id is required"}), 400
    
    if not reason or not reason.strip():
        return jsonify({"error": "Rejection reason is required"}), 400
    
    course = Course.query.get(course_id)
    if not course:
        return jsonify({"error": "Course not found"}), 404
    
    if course.status != "pending":
        return jsonify({"error": "Course is no longer pending"}), 400
    
    try:
        import shutil
        
        center_user = User.query.filter_by(center_id=course.center_id).first()
        
        videos = CourseVideo.query.filter_by(course_id=course_id).all()
        for video in videos:
            if video.video_url and os.path.exists(video.video_url):
                try:
                    os.remove(video.video_url)
                except:
                    pass
            db.session.delete(video)
        
        files = CourseFile.query.filter_by(course_id=course_id).all()
        for file in files:
            if file.filepath and os.path.exists(file.filepath):
                try:
                    os.remove(file.filepath)
                except:
                    pass
            db.session.delete(file)
        
        tabs = CourseTab.query.filter_by(course_id=course_id).all()
        for tab in tabs:
            db.session.delete(tab)
        
        course_video_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'videos', str(course_id))
        course_files_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'course_files', str(course_id))
        
        if os.path.exists(course_video_dir):
            try:
                shutil.rmtree(course_video_dir)
            except:
                pass
        
        if os.path.exists(course_files_dir):
            try:
                shutil.rmtree(course_files_dir)
            except:
                pass
        
        course.status = "rejected"
        course.rejection_reason = reason
        
        course_request = CourseRequest.query.filter_by(course_id=course_id).first()
        if course_request:
            course_request.status = "rejected"
            course_request.reviewed_at = db.func.current_timestamp()
            course_request.reviewed_by = user.id
            course_request.rejection_reason = reason
            db.session.delete(course_request)
        
        if center_user:
            notification = Notification(
                user_id=center_user.id,
                content=f"❌ Your course '{course.title}' was rejected. Reason: {reason}",
                read=False,
                type="error",
                timestamp=datetime.utcnow()
            )
            db.session.add(notification)
        
        existing_stats = StatsStaffs.query.filter_by(action="reject_course", userid=user.id).first()
        if existing_stats:
            existing_stats.howmany += 1
        else:
            new_stats = StatsStaffs(action="reject_course", howmany=1, userid=user.id)
            db.session.add(new_stats)
        
        db.session.delete(course)
        db.session.commit()
        return jsonify({
            "success": True,
            "message": "Course rejected and all files deleted"
        })
    
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500

@app.route("/api/approve-course/<int:course_id>", methods=["POST"])
@rate_limit(max_requests=20, window_seconds=60, action_name='approve_course')
def approve_course(course_id):
    if not session.get("logged_in"):
        return jsonify({"error": "Not authenticated"}), 401
    
    ip_check = check_ip_consistency()
    if ip_check:
        return ip_check
    
    user = User.query.filter_by(id=session["id"]).first()
    user_permissions = premissionsrole.get(user.role, [])
    if "*" not in user_permissions and "accept_or_reject_create_course_request" not in user_permissions:
        return jsonify({"error": "Unauthorized"}), 403
    
    course = Course.query.get(course_id)
    if not course:
        return jsonify({"error": "Course not found"}), 404
    
    if course.status != "pending":
        return jsonify({"error": "Course is no longer pending"}), 400
    
    try:
        course.verified = True
        course.status = "approved"
        
        course_request = CourseRequest.query.filter_by(course_id=course_id).first()
        if course_request:
            course_request.status = "approved"
            course_request.reviewed_at = db.func.current_timestamp()
            course_request.reviewed_by = user.id
            course_request.moderator_notes = request.json.get("notes") if request.json else None
        
        center_user = User.query.filter_by(center_id=course.center_id).first()
        if center_user:
            notification = Notification(
                user_id=center_user.id,
                content=f"✅ Your course '{course.title}' has been approved and is now live!",
                read=False,
                type="success",
                timestamp=datetime.utcnow()
            )
            db.session.add(notification)
        
        existing_stats = StatsStaffs.query.filter_by(action="approve_course", userid=user.id).first()
        if existing_stats:
            existing_stats.howmany += 1
        else:
            new_stats = StatsStaffs(action="approve_course", howmany=1, userid=user.id)
            db.session.add(new_stats)
        
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": "Course approved and published successfully",
            "course_id": course.id
        })
    
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500

@app.route("/api/reject-course/<int:course_id>", methods=["POST"])
@rate_limit(max_requests=20, window_seconds=60, action_name='reject_course')
def reject_course(course_id):
    if not session.get("logged_in"):
        return jsonify({"error": "Not authenticated"}), 401
    
    ip_check = check_ip_consistency()
    if ip_check:
        return ip_check
    
    user = User.query.filter_by(id=session["id"]).first()
    user_permissions = premissionsrole.get(user.role, [])
    if "*" not in user_permissions and "accept_or_reject_create_course_request" not in user_permissions:
        return jsonify({"error": "Unauthorized"}), 403
    
    course = Course.query.get(course_id)
    if not course:
        return jsonify({"error": "Course not found"}), 404
    
    if course.status != "pending":
        return jsonify({"error": "Course is no longer pending"}), 400
    
    reason = request.json.get("rejection_reason") if request.json else None
    if not reason or not reason.strip():
        return jsonify({"error": "Rejection reason is required"}), 400
    
    try:
        import shutil
        
        center_user = User.query.filter_by(center_id=course.center_id).first()
        
        videos = CourseVideo.query.filter_by(course_id=course_id).all()
        for video in videos:
            if video.video_url and os.path.exists(video.video_url):
                try:
                    os.remove(video.video_url)
                except:
                    pass
            db.session.delete(video)
        
        files = CourseFile.query.filter_by(course_id=course_id).all()
        for file in files:
            if file.filepath and os.path.exists(file.filepath):
                try:
                    os.remove(file.filepath)
                except:
                    pass
            db.session.delete(file)
        
        tabs = CourseTab.query.filter_by(course_id=course_id).all()
        for tab in tabs:
            db.session.delete(tab)
        
        course_video_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'videos', str(course_id))
        course_files_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'course_files', str(course_id))
        
        if os.path.exists(course_video_dir):
            try:
                shutil.rmtree(course_video_dir)
            except:
                pass
        
        if os.path.exists(course_files_dir):
            try:
                shutil.rmtree(course_files_dir)
            except:
                pass
        
        course.status = "rejected"
        course.rejection_reason = reason
        
        course_request = CourseRequest.query.filter_by(course_id=course_id).first()
        if course_request:
            course_request.status = "rejected"
            course_request.reviewed_at = db.func.current_timestamp()
            course_request.reviewed_by = user.id
            course_request.rejection_reason = reason
            db.session.delete(course_request)
        
        if center_user:
            notification = Notification(
                user_id=center_user.id,
                content=f"❌ Your course '{course.title}' was rejected. Reason: {reason}",
                read=False,
                type="error",
                timestamp=datetime.utcnow()
            )
            db.session.add(notification)
        
        existing_stats = StatsStaffs.query.filter_by(action="reject_course", userid=user.id).first()
        if existing_stats:
            existing_stats.howmany += 1
        else:
            new_stats = StatsStaffs(action="reject_course", howmany=1, userid=user.id)
            db.session.add(new_stats)
        
        db.session.delete(course)
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": "Course rejected and all files deleted",
            "reason": reason
        })
    
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500


# ==================== TEST MANAGEMENT ROUTES ====================

@app.route("/api/get-tests")
def get_tests():
    return jsonify([{"id": test.id, "title": test.title, "description": test.description} for test in Test.query.all()])

@app.route("/api/get-test-questions/<int:test_id>")
def get_test_questions(test_id):
    questions = Question.query.filter_by(test_id=test_id).all()
    return jsonify([{
        "id": q.id,
        "text": q.text,
        "options": q.options,
        "correct_answer": q.correct_answer
    } for q in questions])

@app.route("/api/add-test", methods=["POST"])
@rate_limit(max_requests=10, window_seconds=60, action_name='add_test')
def add_test():
    if checkhavecentercurrentuser() == False:
        return jsonify({"error": "Only centers can add tests"}), 403
    
    data = request.get_json()
    title = data.get("title")
    description = data.get("description")
    questions = data.get("questions", [])
    
    if not title:
        return jsonify({"error": "Title is required"}), 400
    
    # FIX: Get actual user center_id instead of hardcoded 1
    user = User.query.filter_by(id=session.get("id")).first()
    new_test = Test(title=title, description=description, center_id=user.center_id)
    db.session.add(new_test)
    db.session.commit()
    
    for q in questions:
        new_question = Question(
            text=q["text"],
            options=str(q["options"]),
            correct_answer=q["correct_answer"],
            test_id=new_test.id
        )
        db.session.add(new_question)
    db.session.commit()
    return jsonify({"message": "Test added successfully"}), 201

@app.route("/api/changetest/<int:test_id>", methods=["POST"])
@rate_limit(max_requests=10, window_seconds=60, action_name='change_test')
def change_test(test_id):
    if checkhavecentercurrentuser() == False:
        return jsonify({"error": "Only centers can edit tests"}), 403
    
    getcurrentuser_center_id = User.query.filter_by(id=session.get("id")).first().center_id
    test = Test.query.filter_by(id=test_id).first()
    if not test:
        return jsonify({"error": "Test not found"}), 404
    
    getcource_center_id = test.center_id
    if getcurrentuser_center_id != getcource_center_id:
        return jsonify({"error": "You can only edit tests from your center"}), 403
    
    data = request.get_json()
    test.title = data.get("title", test.title)
    test.description = data.get("description", test.description)
    test.center_id = data.get("center_id", test.center_id)
    db.session.commit()
    
    questions = data.get("questions", [])
    for q in questions:
        question = Question.query.filter_by(id=q["id"], test_id=test_id).first()
        if question:
            question.text = q.get("text", question.text)
            question.options = str(q.get("options", eval(question.options)))
            question.correct_answer = q.get("correct_answer", question.correct_answer)
    db.session.commit()
    
    return jsonify({"message": "Test updated successfully"}), 200

@app.route("/api/deletetest/<int:test_id>", methods=["DELETE"])
@rate_limit(max_requests=10, window_seconds=60, action_name='deletetest')
def delete_test(test_id):
    if checkhavecentercurrentuser() == False:
        return jsonify({"error": "Only centers can delete tests"}), 403
    
    getcurrentuser_center_id = User.query.filter_by(id=session.get("id")).first().center_id
    test = Test.query.filter_by(id=test_id).first()
    if not test:
        return jsonify({"error": "Test not found"}), 404
    
    getcource_center_id = test.center_id
    if getcurrentuser_center_id != getcource_center_id:
        return jsonify({"error": "You can only delete tests from your center"}), 403
    
    db.session.delete(test)
    db.session.commit()
    return jsonify({"message": "Test deleted successfully"}), 200

# ==================== REALS MANAGEMENT ROUTES ====================

@app.route("/api/deletereal/<int:real_id>", methods=["DELETE"])
@rate_limit(max_requests=10, window_seconds=60, action_name='deletereal')
def delete_real(real_id):
    if checkhavecentercurrentuser() == False:
        return jsonify({"error": "Only centers can delete reals"}), 403
    
    getcurrentuser_center_id = User.query.filter_by(id=session.get("id")).first().center_id
    real = Reals.query.filter_by(id=real_id).first()
    if not real:
        return jsonify({"error": "Real not found"}), 404
    
    getcource_center_id = real.center_id
    if getcurrentuser_center_id != getcource_center_id:
        return jsonify({"error": "You can only delete reals from your center"}), 403
    
    db.session.delete(real)
    db.session.commit()
    return jsonify({"message": "Real deleted successfully"}), 200


# ==================== REELS/REALS FEATURE ROUTES ====================
@app.route("/reels")
@app.route("/Reels")
def reels_page():
    """Display reels feed page"""
    if not session.get("logged_in"):
        return redirect("/login")
    # give badge
    badge_name = "Reel Viewer"
    badge_description = "Awarded for viewing reels"
    badge = Badges.query.filter_by(name=badge_name, user_id=session.get("id")).first()
    if not badge:
        badge = Badges(name=badge_name, description=badge_description, user_id=session.get("id"))
        db.session.add(badge)
        db.session.flush()
    return render_template("reals.html")


@app.route("/create-reel")
def create_reel_page():
    """Display create reel page (center only)"""
    if not session.get("logged_in"):
        return redirect("/login")
    
    user = User.query.filter_by(id=session.get("id")).first()
    if not user:
        return redirect("/login")
    
    user = User.query.filter_by(id=session.get("id")).first()
    if not user.center_id:
        flash("You must be associated with a center to create reels", "error")
        return redirect("/reels")
    # give badge
    badge_name = "Reel Creator"
    badge_description = "Awarded for creating reels"
    if givebadge(session.get("id"), badge_name, badge_description):
        flash("Congratulations! You've earned the 'Reel Creator' badge for creating your first reel!", "success")
    return render_template("CreateReals.html")

@app.route("/uploads/reels/<int:center_id>/<filename>")
def serve_reel_video(center_id, filename):
    """Serve uploaded reel videos"""
    return send_from_directory(os.path.join(UPLOAD_FOLDER, 'reels', str(center_id)), filename)
@app.route("/api/reals/upload-video", methods=["POST"])
@rate_limit(max_requests=10, window_seconds=60, action_name='upload_video')
def upload_reel_video():
    """Upload video file for reel (center only)"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    
    user = User.query.filter_by(id=session.get("id")).first()
    if not user.center_id:
        return jsonify({"error": "User is not associated with any center"}), 403
    if "video" not in request.files:
        return jsonify({"error": "No video file provided"}), 400
    
    video_file = request.files["video"]
    if video_file.filename == "":
        return jsonify({"error": "No file selected"}), 400
    
    # Validate file extension
    ALLOWED_VIDEO_EXTENSIONS = {'mp4', 'webm', 'ogg', 'mov', 'avi', 'mkv'}
    if not ('.' in video_file.filename and 
            video_file.filename.rsplit('.', 1)[1].lower() in ALLOWED_VIDEO_EXTENSIONS):
        return jsonify({"error": "Only video files are allowed (mp4, webm, ogg, mov, avi, mkv)"}), 400
    
    # Check file size (max 500 MB for videos)
    max_video_size = 500 * 1024 * 1024
    video_file.seek(0, 2)
    file_size = video_file.tell()
    video_file.seek(0)
    
    if file_size > max_video_size:
        return jsonify({"error": "Video file too large (max 500 MB)"}), 400
    
    try:
        # Create reels upload directory if it doesn't exist
        reels_upload_dir = os.path.join(UPLOAD_FOLDER, 'reels', str(user.center_id))
        os.makedirs(reels_upload_dir, exist_ok=True)
        
        # Generate secure filename
        filename = secure_filename(video_file.filename)
        unique_filename = f"{uuid.uuid4().hex}_{filename}"
        filepath = os.path.join(reels_upload_dir, unique_filename)
        
        # Save file
        video_file.save(filepath)
        
        # Return the relative path for serving
        relative_path = filepath.replace('\\', '/')
        
        return jsonify({
            "message": "Video uploaded successfully",
            "video_url": f"{request.host_url}{relative_path}"
        }), 200
    
    except Exception as e:
        return jsonify({"error": f"Upload failed: {str(e)}"}), 500


class OlympiadQuestion(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    olympiad_id = db.Column(db.Integer, db.ForeignKey("olympiad.id"), nullable=False)
    question_text = db.Column(db.Text, nullable=False)
    option_a = db.Column(db.String(300), nullable=False)
    option_b = db.Column(db.String(300), nullable=False)
    option_c = db.Column(db.String(300), nullable=True)
    option_d = db.Column(db.String(300), nullable=True)
    correct_option = db.Column(db.String(1), nullable=False)  # 'A','B','C','D'
    points = db.Column(db.Integer, nullable=False, default=10)
    order_num = db.Column(db.Integer, nullable=False, default=1)
    olympiad = db.relationship("Olympiad", backref="questions")

class OlympiadParticipant(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    olympiad_id = db.Column(db.Integer, db.ForeignKey("olympiad.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    score = db.Column(db.Integer, nullable=False, default=0)
    finished = db.Column(db.Boolean, nullable=False, default=False)
    started_at = db.Column(db.DateTime, nullable=False, default=db.func.current_timestamp())
    finished_at = db.Column(db.DateTime, nullable=True)
    olympiad = db.relationship("Olympiad", backref="participants")
    user = db.relationship("User", backref="olympiad_results")

class OlympiadAnswer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    participant_id = db.Column(db.Integer, db.ForeignKey("olympiad_participant.id"), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey("olympiad_question.id"), nullable=False)
    chosen_option = db.Column(db.String(1), nullable=False)
    is_correct = db.Column(db.Boolean, nullable=False, default=False)
    participant = db.relationship("OlympiadParticipant", backref="answers")
    question = db.relationship("OlympiadQuestion", backref="answers")

class OlympiadChatMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    olympiad_id = db.Column(db.Integer, db.ForeignKey("olympiad.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    message = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, nullable=False, default=db.func.current_timestamp())
    olympiad = db.relationship("Olympiad", backref="chat_messages")
    user = db.relationship("User", backref="olympiad_chats")


@app.route("/api/reals/create", methods=["POST"])
@rate_limit(max_requests=10, window_seconds=60, action_name='create_reel')
def create_reel():
    """Create a new reel (center only)"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    

    user = User.query.filter_by(id=session.get("id")).first()
    if not user.center_id:
        return jsonify({"error": "User is not associated with any center"}), 403
    
    data = request.get_json()
    if not data:
        return jsonify({"error": "Invalid request"}), 400
    
    if not data.get("title") or not data.get("video_url"):
        return jsonify({"error": "Title and video URL required"}), 400
    
    try:
        new_reel = Reals(
            title=data.get("title"),
            description=data.get("description", ""),
            video_url=data.get("video_url"),
            center_id=int(user.center_id)
        )
        db.session.add(new_reel)
        db.session.commit()
        
        return jsonify({
            "message": "Reel created successfully",
            "reel_id": new_reel.id
        }), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500


@app.route("/api/reals", methods=["GET"])
def get_reals():
    """Get reels feed (paginated)"""
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 10, type=int)
    
    reals = Reals.query.order_by(Reals.created_at.desc()).paginate(page=page, per_page=per_page)
    
    result = []
    for reel in reals.items:
        user_id = session.get("id") if session.get("logged_in") else None
        user_reaction = None
        if user_id:
            reaction = RealLike.query.filter_by(user_id=user_id, reel_id=reel.id).first()
            if reaction:
                user_reaction = reaction.like_type
        
        result.append({
            "id": reel.id,
            "title": reel.title,
            "description": reel.description,
            "video_url": reel.video_url,
            "likes": reel.likes,
            "dislikes": reel.dislikes,
            "comments_count": len(reel.coments),
            "center_id": reel.center_id,
            "center_name": reel.center.name if reel.center else "Unknown",
            "created_at": reel.created_at.isoformat(),
            "user_reaction": user_reaction
        })
    
    return jsonify({
        "items": result,
        "total": reals.total,
        "pages": reals.pages,
        "current_page": page
    }), 200


@app.route("/api/reals/<int:reel_id>", methods=["GET"])
def get_reel_detail(reel_id):
    """Get reel details"""
    reel = Reals.query.filter_by(id=reel_id).first()
    if not reel:
        return jsonify({"error": "Reel not found"}), 404
    
    user_id = session.get("id") if session.get("logged_in") else None
    user_reaction = None
    if user_id:
        reaction = RealLike.query.filter_by(user_id=user_id, reel_id=reel.id).first()
        if reaction:
            user_reaction = reaction.like_type
    
    return jsonify({
        "id": reel.id,
        "title": reel.title,
        "description": reel.description,
        "video_url": reel.video_url,
        "likes": reel.likes,
        "dislikes": reel.dislikes,
        "comments_count": len(reel.coments),
        "center_id": reel.center_id,
        "center_name": reel.center.name if reel.center else "Unknown",
        "created_at": reel.created_at.isoformat(),
        "user_reaction": user_reaction
    }), 200


@app.route("/api/reals/<int:reel_id>/like", methods=["POST"])
@rate_limit(max_requests=20, window_seconds=60, action_name='like_reel')
def like_reel(reel_id):
    """Like a reel"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    
    reel = Reals.query.filter_by(id=reel_id).first()
    if not reel:
        return jsonify({"error": "Reel not found"}), 404
    
    user_id = session.get("id")
    existing = RealLike.query.filter_by(user_id=user_id, reel_id=reel_id).first()
    
    if existing:
        if existing.like_type == "like":
            # Toggle off the like
            db.session.delete(existing)
            reel.likes -= 1
            message = "Like removed"
        else:
            # Change from dislike to like
            reel.dislikes -= 1
            existing.like_type = "like"
            reel.likes += 1
            message = "Changed to like"
    else:
        # Add new like
        new_like = RealLike(user_id=user_id, reel_id=reel_id, like_type="like")
        db.session.add(new_like)
        reel.likes += 1
        message = "Reel liked"
    
    db.session.commit()
    return jsonify({
        "message": message,
        "likes": reel.likes,
        "dislikes": reel.dislikes
    }), 200

# edit comment
@app.route("/api/reals/comment/<int:comment_id>", methods=["PATCH"])
@rate_limit(max_requests=10, window_seconds=60, action_name='edit_comment')
def edit_reel_comment(comment_id):
    """Edit a comment on reel"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    
    comment = RealsComment.query.filter_by(id=comment_id).first()
    if not comment:
        return jsonify({"error": "Comment not found"}), 404
    
    user_id = session.get("id")
    if comment.user_id != user_id and not User.query.filter_by(id=user_id).first().role in ["admin", "manger", "owner", "headadmin"]:
        return jsonify({"error": "Not authorized"}), 403
    
    data = request.get_json()
    if not data or not data.get("content"):
        return jsonify({"error": "Comment content required"}), 400
    
    comment.content = data.get("content")
    db.session.commit()
    
    return jsonify({"message": "Comment updated successfully"}), 200
@app.route("/api/reals/<int:reel_id>/dislike", methods=["POST"])
@rate_limit(max_requests=20, window_seconds=60, action_name='dislike_reel')
def dislike_reel(reel_id):
    """Dislike a reel"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    
    reel = Reals.query.filter_by(id=reel_id).first()
    if not reel:
        return jsonify({"error": "Reel not found"}), 404
    
    user_id = session.get("id")
    existing = RealLike.query.filter_by(user_id=user_id, reel_id=reel_id).first()
    
    if existing:
        if existing.like_type == "dislike":
            # Toggle off the dislike
            db.session.delete(existing)
            reel.dislikes -= 1
            message = "Dislike removed"
        else:
            # Change from like to dislike
            reel.likes -= 1
            existing.like_type = "dislike"
            reel.dislikes += 1
            message = "Changed to dislike"
    else:
        # Add new dislike
        new_dislike = RealLike(user_id=user_id, reel_id=reel_id, like_type="dislike")
        db.session.add(new_dislike)
        reel.dislikes += 1
        message = "Reel disliked"
    
    db.session.commit()
    return jsonify({
        "message": message,
        "likes": reel.likes,
        "dislikes": reel.dislikes
    }), 200
@app.route("/api/get_centers")
def get_centers1():
    """Get all centers"""
    centers = Center.query.all()
    result = []
    for center in centers:
        result.append({
            "id": center.id,
            "name": center.name,
            "location": center.location,
            "description": center.description,
            "verified": center.verified,
            "stars": float(center.stars) if center.stars is not None else 0.0,
            "contact_email": center.contact_email,
            "contact_phone": center.contact_phone,
            "name_teacher": center.name_teacher,
            "site_url": center.site_url,
            "views": center.views or 0,
            "follower": len(center.follower) if hasattr(center.follower, '__len__') else (center.follower or 0),
            "ismefollower": session.get("logged_in") and CenterFollow.query.filter_by(user_id=session.get("id"), center_id=center.id).first() is not None
        })
    return jsonify(result), 200
@app.route("/api/follow_center/<int:center_id>", methods=["POST"])
@rate_limit(max_requests=20, window_seconds=60, action_name='follow_center')
def follow_center(center_id):
    """Follow a center"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    
    center = Center.query.filter_by(id=center_id).first()
    if not center:
        return jsonify({"error": "Center not found"}), 404
    
    user_id = session.get("id")
    existing_follow = CenterFollow.query.filter_by(user_id=user_id, center_id=center_id).first()
    
    message = "Center unfollowed"
    if existing_follow:
        # Unfollow
        db.session.delete(existing_follow)
        center.follower = max(0, center.follower - 1)
    else:
        # Follow
        new_follow = CenterFollow(user_id=user_id, center_id=center_id)
        db.session.add(new_follow)
        center.follower += 1
        message = "Center followed"
    
    db.session.commit()
    return jsonify({
        "message": message,
        "follower_count": center.follower
    }), 200
@app.route("/Centers")
def centers_page1():
    """Display centers listing page"""
    if not session.get("logged_in"):
        return redirect("/login")
    return render_template("centers.html")
@app.route("/api/reals/<int:reel_id>/comments", methods=["GET"])
def get_reel_comments(reel_id):
    """Get comments for a reel"""
    reel = Reals.query.filter_by(id=reel_id).first()
    if not reel:
        return jsonify({"error": "Reel not found"}), 404
    
    comments = RealsComment.query.filter_by(reals_id=reel_id).order_by(RealsComment.created_at.desc()).all()
    
    result = []
    for comment in comments:
        result.append({
            "id": comment.id,
            "user_id": comment.user_id,
            "user_name": comment.user.name or comment.user.email,
            "content": comment.content,
            "created_at": comment.created_at.isoformat(),
            "is_owner": session.get("id") == comment.user_id if session.get("logged_in") else False,
            "is_creatorvideo": int(session.get("id", 0)) == int(reel.center_id or 0) if session.get("logged_in") else False,
        })
    
    return jsonify(result), 200


@app.route("/api/reals/<int:reel_id>/comments", methods=["POST"])
@rate_limit(max_requests=20, window_seconds=60, action_name='comment_reel')
def add_reel_comment(reel_id):
    """Add comment to reel"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    
    reel = Reals.query.filter_by(id=reel_id).first()
    if not reel:
        return jsonify({"error": "Reel not found"}), 404
    
    data = request.get_json()
    if not data or not data.get("content"):
        return jsonify({"error": "Comment content required"}), 400
    
    try:
        new_comment = RealsComment(
            user_id=session.get("id"),
            reals_id=reel_id,
            content=data.get("content")
        )
        db.session.add(new_comment)
        db.session.commit()
        
        return jsonify({
            "message": "Comment added",
            "comment_id": new_comment.id
        }), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500


@app.route("/api/reals/comment/<int:comment_id>", methods=["DELETE"])
@rate_limit(max_requests=10, window_seconds=60, action_name='delete_comment')
def delete_reel_comment(comment_id):
    """Delete a comment from reel"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    
    comment = RealsComment.query.filter_by(id=comment_id).first()
    if not comment:
        return jsonify({"error": "Comment not found"}), 404
    
    user_id = session.get("id")
    if comment.user_id != user_id and not User.query.filter_by(id=user_id).first().role in ["admin", "manger", "owner", "headadmin"]:
        return jsonify({"error": "Not authorized"}), 403
    
    db.session.delete(comment)
    db.session.commit()
    return jsonify({"message": "Comment deleted"}), 200


@app.route("/api/deletereal/<int:real_id>", methods=["DELETE"])
@rate_limit(max_requests=10, window_seconds=60, action_name='deletereal')
def delete_real_updated(real_id):
    """Delete a reel (for backward compatibility and enhanced version)"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    
    user = User.query.filter_by(id=session.get("id")).first()
    if user.role != "center":
        return jsonify({"error": "Only centers can delete reels"}), 403
    
    reel = Reals.query.filter_by(id=real_id).first()
    if not reel:
        return jsonify({"error": "Reel not found"}), 404
    
    if int(user.center_id) != reel.center_id:
        return jsonify({"error": "You can only delete reels from your center"}), 403
    
    db.session.delete(reel)
    db.session.commit()
    return jsonify({"message": "Reel deleted successfully"}), 200


# ==================== FILE UPLOAD ROUTES ====================

@app.route("/api/uploadfile")
@rate_limit(max_requests=5, window_seconds=60, action_name="upload_file")
def upload_file():
    if "file" not in request.files:
        return jsonify({"error": "No file part"}), 400
    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No selected file"}), 400
    filename = secure_filename(file.filename)
    unique_filename = f"{uuid.uuid4().hex}_{filename}"
    upload_path = os.path.join("uploads", unique_filename)
    file.save(upload_path)
    return jsonify({"message": "File uploaded successfully", "filename": unique_filename}), 200


# ==================== STATS & RATE LIMIT ROUTES ====================

@app.route("/stats/<category>")
def stats(category):
    if session.get("logged_in"):
        ip_check = check_ip_consistency()
        if ip_check:
            return ip_check
        user = User.query.filter_by(id=session["id"]).first()
        if user and user.role in ["admin", "manger", "headadmin", "owner"]:
            if category == "manger":
                stats_data = StatsStaffs.query.all()
                result = []
                for stat in stats_data:
                    stat_user = User.query.filter_by(id=stat.userid).first()
                    if stat_user:
                        result.append({
                            "id": stat.id,
                            "action": stat.action,
                            "howmany": stat.howmany,
                            "user_id": stat.userid,
                            "user_email": stat_user.email,
                            "user_name": stat_user.name
                        })
                return jsonify(result)
            else:
                return jsonify({"error": "Invalid category"}), 400
    return redirect("/login")

@app.route("/api/set-rate-limit", methods=["POST"])
def set_rate_limit():
    if session.get("logged_in"):
        ip_check = check_ip_consistency()
        if ip_check:
            return ip_check
        user = User.query.filter_by(id=session["id"]).first()
        if user and user.role in ["admin", "manger", "headadmin", "owner"]:
            data = request.get_json()
            user_id = data.get("user_id")
            max_requests = data.get("max_requests", 5)
            window_seconds = data.get("window_seconds", 60)
            
            if not user_id:
                return jsonify({"error": "user_id is required"}), 400
            
            key = f"rate_limit_config:{user_id}"
            redis_client.setex(key, 86400, f"{max_requests}:{window_seconds}")
            
            existing_stats = StatsStaffs.query.filter_by(action="set_rate_limit", userid=user.id).first()
            if existing_stats:
                existing_stats.howmany += 1
            else:
                new_stats = StatsStaffs(action="set_rate_limit", howmany=1, userid=user.id)
                db.session.add(new_stats)
            db.session.commit()
            
            return jsonify({"message": "Rate limit configured"})
    return redirect("/login")


# ==================== TOP & RANKING ROUTES ====================

@app.route("/top/<category>")
def top(category):
    if not session.get("logged_in"):
        return redirect("/login")
    
    categorys = ["centers", "courses", "tests", "olympiads", "users", "reals"]
    filtered_category = category.lower()
    
    if filtered_category not in categorys:
        return jsonify({"error": "Invalid category"}), 400
    
    if filtered_category == "centers":
        items = Center.query.order_by(Center.stars.desc()).limit(5).all()
        return jsonify([{
            "id": c.id,
            "name": c.name,
            "location": c.location,
            "description": c.description,
            "contact_email": c.contact_email,
            "contact_phone": c.contact_phone,
            "name_teacher": c.name_teacher,
            "site_url": c.site_url,
            "stars": c.stars,
            "verified": c.verified,
            "views": c.views
        } for c in items])
    
    if filtered_category == "reals":
        items = Reals.query.order_by(Reals.likes.desc()).limit(5).all()
        return jsonify([{
            "id": c.id,
            "title": c.title,  # FIX: Changed from tiitle to title
            "description": c.description,
            "center_id": c.center_id,
            "likes": c.likes,
        } for c in items])
    
    if filtered_category == "courses":
        items = Course.query.filter_by(verified=True).filter(Course.status != "pending").order_by(Course.stars.desc()).limit(5).all()
        return jsonify([{
            "id": c.id,
            "name": c.title,  # FIX: Changed from c.name to c.title
            "description": c.description,
            "center_id": c.center_id,
            "stars": c.stars,
            "verified": c.verified,
            "views": c.views
        } for c in items])
    
    if filtered_category == "tests":
        items = Test.query.order_by(Test.stars.desc()).limit(5).all()
        return jsonify([{
            "id": c.id,
            "name": c.title,  # FIX: Changed from c.name to c.title
            "description": c.description,
            "center_id": c.center_id,
            "stars": c.stars,
            "verified": c.verified,
            "views": c.views
        } for c in items])
    
    if filtered_category == "olympiads":
        items = Olympiad.query.order_by(Olympiad.date.desc()).limit(5).all()  # FIX: Changed from .stars to .date
        return jsonify([{
            "id": c.id,
            "title": c.title,  # FIX: Changed from name to title
            "description": c.description,
            "date": c.date.isoformat(),
            "prize": c.prize,
            "icon": c.icon
        } for c in items])
    
    if filtered_category == "users":
        items = User.query.order_by(User.level.desc()).limit(5).all()
        return jsonify([{
            "id": c.id,
            "name": c.name,


            "level": c.level,
            "points": c.points,

        } for c in items])


# ==================== COURSE UPLOAD & MODERATION ROUTES ====================

@app.route("/course-upload")
def course_upload_page():
    """Course upload page for centers"""
    if not session.get("logged_in"):
        return redirect("/login")
    
    user = User.query.filter_by(id=session["id"]).first()
    if not user.center_id:
        flash("You must be associated with a center to upload courses", "error")
        return redirect("/Home")
    
    return render_template("course_upload_enhanced.html", user=user)

@app.route("/api/course/submit", methods=["POST"])
@rate_limit(max_requests=5, window_seconds=300, action_name='submit_course')
def submit_course():
    """Submit a new course for moderation"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not authenticated"}), 401
    
    user = User.query.filter_by(id=session["id"]).first()
    if not user.center_id:
        return jsonify({"error": "You must be associated with a center"}), 403
    
    try:
        title = request.form.get("title")
        description = request.form.get("description")
        category = request.form.get("category")
        level = request.form.get("level")
        price = request.form.get("price", "0").strip() if request.form.get("price") else "0"
        duration = request.form.get("duration", "0").strip() if request.form.get("duration") else "0"
        
        # Validate required fields
        if not title or not description or not category:
            return jsonify({"error": "Missing required fields"}), 400
        
        course = Course(
            title=title,
            description=description,
            center_id=user.center_id,
            category=category,
            level=level,
            duration=float(duration) if duration else 0,
            price=float(price) if price else 0,
            verified=False,
            status="pending"
        )
        db.session.add(course)
        db.session.flush()
        
        # Handle thumbnail
        thumbnail = request.files.get("thumbnail")
        if thumbnail and thumbnail.filename and allowed_file(thumbnail.filename):
            filename = secure_filename(f"course_{course.id}_thumb_{thumbnail.filename}")
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], 'thumbnails', filename)
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            thumbnail.save(filepath)
            course.thumbnail_url = filepath  # Save thumbnail path to course
        
        # Handle tabs
        tabs_data = request.form.get("tabs")
        if tabs_data:
            import json
            tabs = json.loads(tabs_data)
            for tab in tabs:
                course_tab = CourseTab(
                    title=tab.get("title"),
                    description=tab.get("description"),
                    order=tab.get("order", 1),
                    course_id=course.id
                )
                db.session.add(course_tab)
        
        # Handle videos - FIXED
        videos = request.files.getlist("videos[]")
        videos_data = request.form.get("videos_info")
        video_id_map = {}
        total_duration = 0
        
        if videos and len(videos) > 0:
            videos_info = []
            if videos_data:
                import json
                try:
                    videos_info = json.loads(videos_data)
                except:
                    videos_info = []
            
            for idx, video_file in enumerate(videos):
                # Check if file exists and has content
                if not video_file or not video_file.filename:
                    continue
                    
                if not allowed_file(video_file.filename):
                    continue
                
                # Create unique filename
                filename = secure_filename(f"course_{course.id}_video_{idx}_{video_file.filename}")
                video_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'videos', str(course.id))
                os.makedirs(video_dir, exist_ok=True)
                filepath = os.path.join(video_dir, filename)
                
                # Save video file
                video_file.save(filepath)
                
                # Verify file was saved
                if not os.path.exists(filepath):
                    continue
                
                file_size = os.path.getsize(filepath)
                if file_size == 0:
                    os.remove(filepath)
                    continue
                
                # Auto-detect video duration
                video_duration = 0
                try:
                    video_duration = get_video_duration(filepath)
                    total_duration += video_duration
                except Exception as e:
                    print(f"Error getting video duration: {e}")
                    # Set default duration if detection fails
                    video_duration = 0
                
                video_info = videos_info[idx] if idx < len(videos_info) else {}
                
                course_video = CourseVideo(
                    title=video_info.get("title", f"Video {idx + 1}"),
                    description=video_info.get("description", ""),
                    duration=video_duration,
                    section=video_info.get("section", ""),
                    video_url=filepath,
                    filename=filename,
                    file_size=file_size,
                    course_id=course.id
                )
                db.session.add(course_video)
                db.session.flush()
                video_id_map[idx] = course_video.id
        
        # Handle resources
        resources = request.files.getlist("resources[]")
        resources_data = request.form.get("resources_info")
        if resources_data:
            import json
            try:
                resources_info = json.loads(resources_data)
            except:
                resources_info = []
                
            for idx, res_file in enumerate(resources):
                if not res_file or not res_file.filename:
                    continue
                    
                if res_file and allowed_file(res_file.filename):
                    filename = secure_filename(f"course_{course.id}_resource_{idx}_{res_file.filename}")
                    resource_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'course_files', str(course.id))
                    os.makedirs(resource_dir, exist_ok=True)
                    filepath = os.path.join(resource_dir, filename)
                    res_file.save(filepath)
                    
                    # Verify file was saved
                    if not os.path.exists(filepath):
                        continue

                    info = resources_info[idx] if idx < len(resources_info) else {}
                    video_index = info.get("video_index")
                    title = info.get("title", filename)
                    vid_id = video_id_map.get(video_index) if video_index is not None else None

                    course_file = CourseFile(
                        filename=title,
                        filepath=filepath,
                        course_id=course.id,
                        video_id=vid_id,
                        file_type=res_file.filename.rsplit('.', 1)[1].lower() if '.' in res_file.filename else None,
                        file_size=os.path.getsize(filepath)
                    )
                    db.session.add(course_file)
        
        # Handle additional files
        files = request.files.getlist("files[]")
        files_data = request.form.get("files_info")
        
        if files_data:
            import json
            try:
                files_info = json.loads(files_data)
            except:
                files_info = []
            
            for idx, file in enumerate(files):
                if not file or not file.filename:
                    continue
                    
                if file and allowed_file(file.filename):
                    filename = secure_filename(f"course_{course.id}_file_{idx}_{file.filename}")
                    file_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'course_files', str(course.id))
                    os.makedirs(file_dir, exist_ok=True)
                    filepath = os.path.join(file_dir, filename)
                    file.save(filepath)
                    
                    # Verify file was saved
                    if not os.path.exists(filepath):
                        continue
                    
                    file_info = files_info[idx] if idx < len(files_info) else {}
                    
                    course_file = CourseFile(
                        filename=file_info.get("title", filename),
                        filepath=filepath,
                        course_id=course.id,
                        file_type=file.filename.rsplit('.', 1)[1].lower() if '.' in file.filename else None,
                        file_size=os.path.getsize(filepath)
                    )
                    db.session.add(course_file)
        
        # Create course request
        course_request = CourseRequest(
            course_id=course.id,
            center_id=user.center_id,
            status="pending"
        )
        db.session.add(course_request)
        
        # Update course total duration (convert seconds to minutes)
        course.duration = round(total_duration / 60, 2) if total_duration > 0 else 0
        
        db.session.commit()
        # give badge and points to user
        user.points += 100  # Award points for submitting a course
        badge_name = "Course Creator"
        badge_description = "Awarded for creating and submitting a course"
        givebadge(user.id, badge_name, badge_description)
        db.session.commit()

        
        return jsonify({
            "success": True,
            "message": "Course submitted successfully for moderation",
            "course_id": course.id,
            "videos_uploaded": len(video_id_map)
        }), 201
        
    except Exception as e:
        db.session.rollback()
        print(f"Error submitting course: {str(e)}")  # Add logging
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500.



@app.route("/api/moderation/requests")
def get_moderation_requests():
    """Get all course moderation requests"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not authenticated"}), 401
    
    user = User.query.filter_by(id=session["id"]).first()
    allowed_roles = ["owner", "headadmin", "manger", "admin", "manger"]
    if user.role not in allowed_roles:
        return jsonify({"error": "Unauthorized"}), 403
    
    status = request.args.get("status", "all")
    
    query = CourseRequest.query
    if status != "all":
        query = query.filter_by(status=status)
    
    requests = query.order_by(CourseRequest.submitted_at.desc()).all()
    
    data = []
    for req in requests:
        course = req.course
        center = req.center
        
        tabs = CourseTab.query.filter_by(course_id=course.id).all()
        videos = CourseVideo.query.filter_by(course_id=course.id).all()
        files = CourseFile.query.filter_by(course_id=course.id).all()
        
        data.append({
            "id": req.id,
            "course_id": course.id,
            "title": course.title,
            "description": course.description,
            "center_name": center.name,
            "center_id": center.id,
            "status": req.status,
            "submitted_at": req.submitted_at.isoformat(),
            "reviewed_at": req.reviewed_at.isoformat() if req.reviewed_at else None,
            "rejection_reason": req.rejection_reason,
            "tabs": [{
                "id": t.id,
                "title": t.title,
                "description": t.description,
                "order": t.order
            } for t in tabs],
            "videos": [{
                "id": v.id,
                "title": v.title,
                "description": v.description,
                "duration": v.duration,
                "section": v.section,
                "filename": v.filename,
                "file_size": v.file_size
            } for v in videos],
            "files": [{
                "id": f.id,
                "title": f.filename,
                "filepath": f.filepath,
                "file_type": f.file_type,
                "file_size": f.file_size,
                "video_id": f.video_id
            } for f in files]
        })
    
    stats = {
        "pending": CourseRequest.query.filter_by(status="pending").count(),
        "approved": CourseRequest.query.filter_by(status="approved").count(),
        "rejected": CourseRequest.query.filter_by(status="rejected").count(),
        "total": CourseRequest.query.count()
    }
    
    return jsonify({"success": True, "data": data, "stats": stats})

@app.route("/api/moderation/approve/<int:request_id>", methods=["POST"])
@rate_limit(max_requests=20, window_seconds=60, action_name='approve_course')
def approve_course_request(request_id):
    """Approve a course request"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not authenticated"}), 401
    
    user = User.query.filter_by(id=session["id"]).first()
    user_permissions = premissionsrole.get(user.role, [])
    if user.role != "manger":
        return jsonify({"error": "Not authenticated"}), 403 
    
    course_request = CourseRequest.query.get(request_id)
    if not course_request:
        return jsonify({"error": "Request not found"}), 404
    
    if course_request.status != "pending":
        return jsonify({"error": "Request already processed"}), 400
    
    try:
        course_request.status = "approved"
        course_request.reviewed_at = db.func.current_timestamp()
        course_request.reviewed_by = user.id
        course_request.moderator_notes = request.json.get("notes") if request.json else None
        
        course = course_request.course
        course.verified = True
        
        center_user = User.query.filter_by(center_id=course.center_id).first()
        if center_user:
            notification = Notification(
                user_id=center_user.id,
                content=f"✅ Your course '{course.title}' has been approved and is now live!",
                read=False,
                type="success",
                timestamp=datetime.utcnow()
            )
            db.session.add(notification)
        
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": "Course approved successfully",
            "course_id": course.id
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500

@app.route("/api/moderation/reject/<int:request_id>", methods=["POST"])
@rate_limit(max_requests=20, window_seconds=60, action_name='reject_course')
def reject_course_request(request_id):
    """Reject a course request and delete all files"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not authenticated"}), 401
    
    user = User.query.filter_by(id=session["id"]).first()
    user_permissions = premissionsrole.get(user.role, [])
    if user.role != "manger":
        return jsonify({"error": "Not authenticated"}), 403 
    
    course_request = CourseRequest.query.get(request_id)
    if not course_request:
        return jsonify({"error": "Request not found"}), 404
    
    if course_request.status != "pending":
        return jsonify({"error": "Request already processed"}), 400
    
    reason = request.json.get("reason") if request.json else None
    if not reason or not reason.strip():
        return jsonify({"error": "Rejection reason is required"}), 400
    
    try:
        course = course_request.course
        center_user = User.query.filter_by(center_id=course.center_id).first()
        
        videos = CourseVideo.query.filter_by(course_id=course.id).all()
        for video in videos:
            if os.path.exists(video.video_url):
                os.remove(video.video_url)
            db.session.delete(video)
        
        files = CourseFile.query.filter_by(course_id=course.id).all()
        for file in files:
            if os.path.exists(file.filepath):
                os.remove(file.filepath)
            db.session.delete(file)
        
        tabs = CourseTab.query.filter_by(course_id=course.id).all()
        for tab in tabs:
            db.session.delete(tab)
        
        course_video_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'videos', str(course.id))
        course_files_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'course_files', str(course.id))
        
        if os.path.exists(course_video_dir):
            import shutil
            shutil.rmtree(course_video_dir)
        
        if os.path.exists(course_files_dir):
            import shutil
            shutil.rmtree(course_files_dir)
        
        course_request.status = "rejected"
        course_request.reviewed_at = db.func.current_timestamp()
        course_request.reviewed_by = user.id
        course_request.rejection_reason = reason
        
        if center_user:
            notification = Notification(
                user_id=center_user.id,
                content=f"❌ Your course '{course.title}' was rejected. Reason: {reason}",
                read=False,
                type="error",
                timestamp=datetime.utcnow()
            )
            db.session.add(notification)
        
        db.session.delete(course_request)
        db.session.delete(course)
        
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": "Course rejected and all files deleted",
            "reason": reason
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500

@app.route("/api/video/<int:video_id>")
def stream_video(video_id):
            """Stream video content with range support"""
            if not session.get("logged_in"):
                return jsonify({"error": "Authentication required"}), 401
            
            video = CourseVideo.query.get(video_id)
            if not video or not os.path.exists(video.video_url):
                return jsonify({"error": "Video not found"}), 404
            
            # Check if user has access to this video's course
            course = Course.query.get(video.course_id)
            if not course or not course.verified:
                user = User.query.filter_by(id=session["id"]).first()
                user_permissions = premissionsrole.get(user.role, [])
                is_moderator = "*" in user_permissions or "accept_or_reject_create_course_request" in user_permissions
                is_owner = user.role in ["owner", "headadmin"]
                
                if not (is_moderator or is_owner):
                    return jsonify({"error": "Access denied"}), 403
                        # check is user paid if need money for course
            if course.price > 0:
                user = User.query.filter_by(id=session["id"]).first()
                if not user:
                    return jsonify({"error": "User not found"}), 404
                
                paiduser=PaidUserCourse.query.filter_by(user_id=user.id, course_id=course.id).first()
                if not paiduser:
                    return jsonify({"error": "Payment required to access this video"}), 402
            try:
                file_size = os.path.getsize(video.video_url)
                    
                # Handle range requests for seeking
                if 'Range' in request.headers:
                    range_header = request.headers['Range']
                    range_match = re.match(r'bytes=(\d+)-(\d*)?', range_header)
                    if range_match:
                        start = int(range_match.group(1))
                        end = int(range_match.group(2) or file_size - 1)
                        
                        with open(video.video_url, 'rb') as f:
                            f.seek(start)
                            data = f.read(end - start + 1)
                        
                        resp = app.response_class(
                            data,
                            status=206,
                            headers={
                                'Content-Range': f'bytes {start}-{end}/{file_size}',
                                'Accept-Ranges': 'bytes',
                                'Content-Length': len(data),
                                'Content-Type': 'video/mp4'
                            }
                        )
                        return resp
                
                return send_file(
                    video.video_url,
                    mimetype='video/mp4',
                    as_attachment=False,
                    download_name=video.filename
                )
            except Exception as e:
                return jsonify({"error": str(e)}), 500

# ==================== COMMENTS AND REVIEWS ====================
@app.route("/.well-known/appspecific/<path:subpath>")
def block_well_known(subpath):
    abort(403)
@app.route("/api/course/<int:course_id>/comments", methods=["GET"])
def get_course_comments(course_id):
    """Get all comments for a course"""
    comments = CourseComment.query.filter_by(course_id=course_id).order_by(CourseComment.timestamp.desc()).all()
    return jsonify([{
        "id": c.id,
        "user_name": c.user.name,
        "user_id": c.user_id,
        "text": c.text,
        "video_id": c.video_id,
        "timestamp": c.timestamp.isoformat(),
        "likes": c.likes
    } for c in comments])

@app.route("/api/course/<int:course_id>/comments", methods=["POST"])
@rate_limit(max_requests=20, window_seconds=60, action_name='post_comment')
def post_course_comment(course_id):
    """Post a comment on a course"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not authenticated"}), 401
    
    data = request.json or {}
    text = data.get("text", "").strip()
    video_id = data.get("video_id")
    
    if not text:
        return jsonify({"error": "Comment text is required"}), 400
    
    try:
        comment = CourseComment(
            course_id=course_id,
            video_id=video_id,
            user_id=session["id"],
            text=text
        )
        db.session.add(comment)
        db.session.commit()
        
        return jsonify({
            "success": True,
            "comment_id": comment.id,
            "message": "Comment posted successfully"
        }), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500

@app.route("/api/course/<int:course_id>/reviews", methods=["GET"])
def get_course_reviews(course_id):
    """Get all reviews for a course"""
    language = request.args.get("language", "en")
    reviews = CourseReview.query.filter_by(course_id=course_id, language=language).order_by(CourseReview.timestamp.desc()).all()
    
    return jsonify([{
        "id": r.id,
        "user_name": r.user.name,
        "user_id": r.user_id,
        "rating": r.rating,
        "title": r.title,
        "text": r.text,
        "language": r.language,
        "timestamp": r.timestamp.isoformat(),
        "helpful_count": r.helpful_count
    } for r in reviews])

@app.route("/api/course/<int:course_id>/reviews", methods=["POST"])
@rate_limit(max_requests=10, window_seconds=60, action_name='post_review')
def post_course_review(course_id):
    """Post a review on a course"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not authenticated"}), 401
    
    data = request.json or {}
    rating = data.get("rating")
    title = data.get("title", "").strip()
    text = data.get("text", "").strip()
    language = data.get("language", "en")
    
    if not rating or not (1 <= int(rating) <= 5):
        return jsonify({"error": "Rating must be between 1 and 5"}), 400
    
    if not title or not text:
        return jsonify({"error": "Title and text are required"}), 400
    
    try:
        # Check if user already reviewed this course
        existing = CourseReview.query.filter_by(
            course_id=course_id,
            user_id=session["id"]
        ).first()
        
        if existing:
            return jsonify({"error": "You have already reviewed this course. Only one review per user is allowed"}), 403
        
        # Create new review
        review = CourseReview(
            course_id=course_id,
            user_id=session["id"],
            rating=int(rating),
            title=title,
            text=text,
            language=language
        )
        db.session.add(review)
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": "Review posted successfully"
        }), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500
# =====================================================================
# OLYMPIAD ROUTES  —  paste into your app.py
# Requires these fields on your Olympiad model (no other db changes):
#   date     = db.Column(db.DateTime, nullable=False)
#   end_time = db.Column(db.DateTime, nullable=True)
#   status   = db.Column(db.String(20), nullable=False, default="upcoming")
#   prize    = db.Column(db.String(200), nullable=True)
#   icon     = db.Column(db.String(10),  nullable=True)
#
# At the very bottom of app.py add ONE line before if __name__=="__main__":
#   start_olympiad_worker()
# =====================================================================

import threading, time

OLYMPIAD_MANAGE_ROLES = ["manger", "headadmin", "owner"]


# ------------------------------------------------------------------
# STATUS HELPER — call on any olympiad object, commit after
# ------------------------------------------------------------------
def sync_status(o):
    """
    Recalculate o.status from current UTC time.
    Returns True if status changed (caller should commit).
    
    upcoming  →  now < o.date
    ongoing   →  o.date <= now < o.end_time  (or no end_time)
    past      →  now >= o.end_time
    """
    now = datetime.utcnow()
    if o.end_time and now >= o.end_time:
        new = "past"
    else:
        new = "ongoing"
    if o.status != new:
        o.status = new
        return True
    return False


# ------------------------------------------------------------------
# EMAIL HELPERS
# ------------------------------------------------------------------
def _send_result_email(to_email, user_name, olympiad_title, score, rank, prize):
    rank_label = {1: "🥇 1st place", 2: "🥈 2nd place", 3: "🥉 3rd place"}.get(rank, f"#{rank}")
    prize_block = (
        f'<div style="background:rgba(244,63,94,.08);border:1px solid rgba(244,63,94,.2);'
        f'border-radius:12px;padding:12px 16px;margin:14px 0;color:#f43f5e">'
        f'<div style="font-weight:700;margin-bottom:4px">🎁 Your Prize</div>{prize}</div>'
    ) if prize else ""

    html = f"""<!DOCTYPE html><html><head><meta charset="UTF-8"></head>
<body style="background:#070b14;font-family:Arial,sans-serif;margin:0;padding:0">
<div style="max-width:480px;margin:36px auto;background:#0d1220;border-radius:18px;
            border:1px solid rgba(251,191,36,.22);overflow:hidden">
  <div style="background:linear-gradient(135deg,#1a1200,#0c1028);padding:28px 24px;
              text-align:center;border-bottom:1px solid rgba(251,191,36,.14)">
    <div style="font-size:2.6rem;margin-bottom:8px">🏆</div>
    <div style="font-size:1.3rem;font-weight:800;color:#fbbf24">{olympiad_title}</div>
    <div style="font-size:.82rem;color:rgba(255,255,255,.45);margin-top:3px">Olympiad Results</div>
  </div>
  <div style="padding:26px 24px">
    <p style="color:#f1f5f9;margin-bottom:14px">Hi <strong>{user_name}</strong> 👋</p>
    <p style="color:rgba(255,255,255,.55);font-size:.84rem;margin-bottom:16px">
      The olympiad has ended. Here are your results:</p>
    <div style="background:#111827;border:1px solid rgba(251,191,36,.18);border-radius:13px;
                padding:18px;text-align:center;margin-bottom:14px">
      <div style="font-size:2.4rem;font-weight:800;color:#fbbf24">{score}</div>
      <div style="font-size:.66rem;color:rgba(255,255,255,.38);text-transform:uppercase;
                  letter-spacing:1px;margin-top:3px">points earned</div>
      <div style="display:inline-block;background:rgba(251,191,36,.14);
                  border:1px solid rgba(251,191,36,.28);color:#fbbf24;border-radius:9px;
                  padding:4px 14px;font-size:.82rem;font-weight:700;margin-top:9px">{rank_label}</div>
    </div>
    {prize_block}
    <p style="color:rgba(255,255,255,.35);font-size:.76rem;line-height:1.5;margin-top:14px">
      Keep learning and join the next olympiad. Good luck!</p>
  </div>
  <div style="padding:14px 24px;border-top:1px solid rgba(255,255,255,.05);
              text-align:center;color:rgba(255,255,255,.2);font-size:.72rem">
    Doppi — Learn, Excel · Automated message</div>
</div>
</body></html>"""

    try:
        email_free_fast_email.send_email_html(
            email_user=EMAIL_USER,
            password_email=EMAIL_PASSWORD,
            to_email=to_email,
            server="smtp.gmail.com",
            port=587,
            subject=f"🏆 Olympiad Results — {olympiad_title}",
            html_text_file=html,
            text=f"Results for {olympiad_title}: {score} pts · {rank_label}",
        )
    except Exception as e:
        print(f"[olympiad email] failed for {to_email}: {e}")


def send_all_result_emails(olympiad_id):
    """
    Fetch all finished participants for olympiad_id,
    rank them, send each a result email.
    Safe to call from a background thread (uses app context).
    """
    with app.app_context():
        try:
            o = Olympiad.query.get(olympiad_id)
            if not o:
                return
            participants = (
                OlympiadParticipant.query
                .filter_by(olympiad_id=olympiad_id, finished=True)
                .order_by(OlympiadParticipant.score.desc())
                .all()
            )
            for rank, p in enumerate(participants, start=1):
                u = User.query.get(p.user_id)
                if not u or not u.email:
                    continue
                _send_result_email(
                    to_email=u.email,
                    user_name=u.name or u.email,
                    olympiad_title=o.title,
                    score=p.score,
                    rank=rank,
                    prize=o.prize if rank <= 3 else None,
                )
        except Exception as e:
            print(f"[olympiad emails] error: {e}")


# ------------------------------------------------------------------
# BACKGROUND WORKER  —  checks every 60 s for expired olympiads
# Call start_olympiad_worker() once at the bottom of app.py
# ------------------------------------------------------------------


# Configuration: Change this to your desired timezone

# ------------------------------------------------------------------
# Background Worker
# ------------------------------------------------------------------
_emails_sent_for = set()   # avoid double-sending on the same worker run
def start_olympiad_worker():
    def _loop():
        while True:
            try:
                with app.app_context():
                    # Use configured timezone
                    now = datetime.now(get_app_timezone())
                    
                    # find olympiads that should be "past" but aren't
                    due = Olympiad.query.filter(
                        Olympiad.end_time != None,
                        Olympiad.status != "past",
                    ).all()
                    
                    for o in due:
                        # ✅ КРИТИЧЕСКИ ВАЖНО: Создаем локальную переменную и проверяем timezone
                        end_time = o.end_time
                        
                        # Если datetime без timezone - добавляем timezone
                        if end_time.tzinfo is None:
                            # Предполагаем что в БД хранится время в timezone приложения
                            end_time = end_time.replace(tzinfo=get_app_timezone())
                        
                        # ✅ Теперь сравниваем end_time (не o.end_time!)
                        if end_time <= now:
                            print(f"[olympiad worker] ⏰ Ending olympiad {o.id}: {o.title}")
                            o.status = "past"
                            db.session.commit()
                            
                            if o.id not in _emails_sent_for:
                                _emails_sent_for.add(o.id)
                                threading.Thread(
                                    target=send_all_result_emails,
                                    args=(o.id,),
                                    daemon=True,
                                ).start()
                    
                    # also flip "upcoming" → "ongoing" for started olympiads
                    started = Olympiad.query.filter(
                        Olympiad.status == "upcoming",
                    ).all()
                    
                    for o in started:
                        # ✅ То же самое для start_date
                        start_date = o.date
                        
                        # Если datetime без timezone - добавляем timezone
                        if start_date.tzinfo is None:
                            start_date = start_date.replace(tzinfo=get_app_timezone())
                        
                        # ✅ Сравниваем start_date (не o.date!)
                        if start_date <= now:
                            print(f"[olympiad worker] ▶️ Starting olympiad {o.id}: {o.title}")
                            o.status = "ongoing"
                            db.session.commit()
                        
            except Exception as e:
                print(f"[olympiad worker] ❌ ERROR: {e}")
                import traceback
                traceback.print_exc()
                
            time.sleep(60)

    threading.Thread(target=_loop, daemon=True, name="olympiad-worker").start()
    print("[olympiad worker] ✅ Started")
# ------------------------------------------------------------------
# ROUTES
# ------------------------------------------------------------------
@app.route("/Olympiads")
def olympiads_list():
    if not session.get("logged_in"):
        return redirect("/login")

    olympiads = Olympiad.query.order_by(Olympiad.date.desc()).all()
    # Ensure timezone awareness for all datetime objects
    for o in olympiads:
        if o.end_time and o.end_time.tzinfo is None:
            o.end_time = o.end_time.replace(tzinfo=get_app_timezone())
        if o.date and o.date.tzinfo is None:
            o.date = o.date.replace(tzinfo=get_app_timezone())
    # Convert to app timezone for display only
    for o in olympiads:
        if o.date and o.date.tzinfo:
            o.display_date = o.date.astimezone(get_app_timezone())
        else:
            o.display_date = o.date
            
        if o.end_time and o.end_time.tzinfo:
            o.display_end_time = o.end_time.astimezone(get_app_timezone())
        else:
            o.display_end_time = o.end_time
    
    return render_template("olympiads_list.html", olympiads=olympiads)

@app.route("/Olympiads/<int:olympiad_id>")
def olympiad_detail(olympiad_id):
    if not session.get("logged_in"):
        return redirect("/login")

    o = Olympiad.query.get_or_404(olympiad_id)

    # Sync status on every page load (catches cases worker hasn't run yet)
    was_past_before = o.status == "past"
    changed = sync_status(o)
    if changed:
        db.session.commit()
        # If it just flipped to past right now, fire emails
        if o.status == "past" and not was_past_before and o.id not in _emails_sent_for:
            _emails_sent_for.add(o.id)
            threading.Thread(
                target=send_all_result_emails, args=(o.id,), daemon=True
            ).start()

    user = User.query.get(session["id"])
    questions_count = OlympiadQuestion.query.filter_by(olympiad_id=olympiad_id).count()
    participant = OlympiadParticipant.query.filter_by(
        olympiad_id=olympiad_id, user_id=user.id
    ).first()
    leaders = (
        OlympiadParticipant.query
        .filter_by(olympiad_id=olympiad_id, finished=True)
        .order_by(OlympiadParticipant.score.desc())
        .limit(10).all()
    )
    chat_messages = (
        OlympiadChatMessage.query
        .filter_by(olympiad_id=olympiad_id)
        .order_by(OlympiadChatMessage.timestamp.asc())
        .limit(30).all()
    )

    return render_template(
        "olympiad_detail.html",
        olympiad=o,
        user=user,
        participant=participant,
        leaders=leaders,
        chat_messages=chat_messages,
        questions_count=questions_count,
    )


@app.route("/api/olympiads/<int:olympiad_id>/start", methods=["POST"])
@rate_limit(max_requests=3, window_seconds=300, action_name="start_olympiad")
def start_olympiad(olympiad_id):
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401

    o = Olympiad.query.get_or_404(olympiad_id)
    sync_status(o); db.session.commit()

    if o.status == "past":
        return jsonify({"error": "This olympiad has ended."}), 403
    if o.status == "upcoming":
        return jsonify({"error": "This olympiad hasn't started yet."}), 403

    uid = session["id"]
    p = OlympiadParticipant.query.filter_by(olympiad_id=olympiad_id, user_id=uid).first()
    if p and p.finished:
        return jsonify({"error": "You already completed this olympiad."}), 400
    if not p:
        p = OlympiadParticipant(olympiad_id=olympiad_id, user_id=uid)
        db.session.add(p); db.session.commit()

    qs = (OlympiadQuestion.query
          .filter_by(olympiad_id=olympiad_id)
          .order_by(OlympiadQuestion.order_num).all())
    payload = []
    for q in qs:
        opts = {"A": q.option_a, "B": q.option_b}
        if q.option_c: opts["C"] = q.option_c
        if q.option_d: opts["D"] = q.option_d
        payload.append({"id": q.id, "text": q.question_text,
                         "options": opts, "points": q.points, "order_num": q.order_num})
    return jsonify({"participant_id": p.id, "questions": payload})


@app.route("/api/olympiads/<int:olympiad_id>/submit", methods=["POST"])
@rate_limit(max_requests=3, window_seconds=300, action_name="submit_olympiad")
def submit_olympiad(olympiad_id):
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401

    o = Olympiad.query.get_or_404(olympiad_id)
    sync_status(o); db.session.commit()

    if o.status == "past":
        return jsonify({"error": "This olympiad has ended. Submission is closed."}), 403

    uid = session["id"]
    p = OlympiadParticipant.query.filter_by(olympiad_id=olympiad_id, user_id=uid).first()
    if not p:     return jsonify({"error": "You haven't started this olympiad."}), 400
    if p.finished: return jsonify({"error": "Already submitted."}), 400

    total = 0
    for qid_str, chosen in ((request.get_json() or {}).get("answers") or {}).items():
        q = OlympiadQuestion.query.get(int(qid_str))
        if not q or q.olympiad_id != olympiad_id: continue
        correct = chosen.upper() == q.correct_option.upper()
        total += q.points if correct else 0
        db.session.add(OlympiadAnswer(
            participant_id=p.id, question_id=q.id,
            chosen_option=chosen.upper(), is_correct=correct))

    p.score = total; p.finished = True; p.finished_at = datetime.utcnow()
    u = User.query.get(uid)
    u.points = (u.points or 0) + total
    if u.points >= 1000:
        u.level = (u.level or 1) + 1; u.points = 0
    db.session.commit()

    rank = OlympiadParticipant.query.filter(
        OlympiadParticipant.olympiad_id == olympiad_id,
        OlympiadParticipant.finished == True,
        OlympiadParticipant.score > total,
    ).count() + 1

    return jsonify({"score": total, "rank": rank,
                    "message": f"You scored {total} points! Rank: #{rank}"})


@app.route("/api/olympiads/<int:olympiad_id>/chat", methods=["GET"])
def get_olympiad_chat(olympiad_id):
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    msgs = (OlympiadChatMessage.query.filter_by(olympiad_id=olympiad_id)
            .order_by(OlympiadChatMessage.timestamp.asc()).limit(60).all())
    return jsonify([{"id": m.id, "user_name": m.user.name or m.user.email,
                     "message": m.message, "timestamp": m.timestamp.isoformat(),
                     "is_me": m.user_id == session["id"]} for m in msgs])


@app.route("/api/olympiads/<int:olympiad_id>/chat", methods=["POST"])
@rate_limit(max_requests=15, window_seconds=60, action_name="olympiad_chat")
def post_olympiad_chat(olympiad_id):
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    o = Olympiad.query.get_or_404(olympiad_id)
    sync_status(o); db.session.commit()
    if o.status == "past":
        return jsonify({"error": "Olympiad ended. Chat is closed."}), 403
    text = ((request.get_json() or {}).get("message") or "").strip()
    if not text or len(text) > 500:
        return jsonify({"error": "Invalid message"}), 400
    db.session.add(OlympiadChatMessage(
        olympiad_id=olympiad_id, user_id=session["id"], message=text))
    db.session.commit()
    return jsonify({"message": "sent"}), 201


@app.route("/api/olympiads/<int:olympiad_id>/leaderboard")
def olympiad_leaderboard(olympiad_id):
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    leaders = (OlympiadParticipant.query
               .filter_by(olympiad_id=olympiad_id, finished=True)
               .order_by(OlympiadParticipant.score.desc()).limit(20).all())
    return jsonify([{"rank": i+1, "user_name": p.user.name or p.user.email,
                     "score": p.score, "is_me": p.user_id == session["id"]}
                    for i, p in enumerate(leaders)])


@app.route("/api/leaders")
def get_general_leaders():
    """Returns top users by points for the general leaderboard"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    
    # Get top 10 users by rank (points and level)
    top_users = User.query.order_by(User.level.desc(), User.points.desc()).limit(10).all()
    
    return jsonify([
        {
            "id": u.id,
            "name": u.name or u.email.split('@')[0],
            "points": u.points,
            "level": u.level
        } for u in top_users
    ])


@app.route("/admin/news/add", methods=["POST"])
def add_news():
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    user = User.query.filter_by(id=session["id"]).first()
    if not user or user.role not in ["headadmin", "owner"]:
        return jsonify({"error": "Unauthorized"}), 403
    
    data = request.json
    title = data.get("title")
    content = data.get("content")
    tag = data.get("tag", "General")
    
    if not title or not content:
        return jsonify({"error": "Title and content are required"}), 400
        
    news_item = News(title=title, content=content, tag=tag)
    db.session.add(news_item)
    db.session.commit()
    
    return jsonify({"success": True, "message": "News added successfully"}), 201

@app.route("/api/news/update/<int:news_id>", methods=["POST"])
def update_news(news_id):
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    user = User.query.filter_by(id=session["id"]).first()
    if not user or user.role not in ["headadmin", "owner"]:
        return jsonify({"error": "Unauthorized"}), 403
    
    news_item = News.query.get(news_id)
    if not news_item:
        return jsonify({"error": "News not found"}), 404
        
    data = request.json
    if "title" in data:
        news_item.title = data["title"]
    if "content" in data:
        news_item.content = data["content"]
    if "tag" in data:
        news_item.tag = data["tag"]
        
    db.session.commit()
    return jsonify({"success": True, "message": "News updated successfully"}), 200

@app.route("/api/news/delete/<int:news_id>", methods=["DELETE"])
def delete_news(news_id):
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    user = User.query.filter_by(id=session["id"]).first()
    if not user or user.role not in ["headadmin", "owner"]:
        return jsonify({"error": "Unauthorized"}), 403
        
    news_item = News.query.get(news_id)
    if not news_item:
        return jsonify({"error": "News not found"}), 404
        
    db.session.delete(news_item)
    db.session.commit()
    return jsonify({"success": True, "message": "News deleted successfully"}), 200


# Manual end — admin only
@app.route("/api/olympiads/<int:olympiad_id>/end", methods=["POST"])
@rate_limit(max_requests=5, window_seconds=60, action_name="end_olympiad")
def end_olympiad(olympiad_id):
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    u = User.query.get(session["id"])
    if u.role not in OLYMPIAD_MANAGE_ROLES:
        return jsonify({"error": "Unauthorized"}), 403

    o = Olympiad.query.get_or_404(olympiad_id)
    if o.status == "past":
        return jsonify({"error": "Already ended."}), 400

    o.status   = "past"
    o.end_time = datetime.utcnow()
    db.session.commit()

    count = OlympiadParticipant.query.filter_by(
        olympiad_id=olympiad_id, finished=True).count()

    if o.id not in _emails_sent_for:
        _emails_sent_for.add(o.id)
        threading.Thread(
            target=send_all_result_emails, args=(o.id,), daemon=True
        ).start()

    return jsonify({"message": f"Olympiad ended. Emailing {count} participants.",
                    "end_time": o.end_time.isoformat()})


# Participants list with emails — admin only
@app.route("/api/olympiads/<int:olympiad_id>/participants")
def olympiad_participants(olympiad_id):
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    u = User.query.get(session["id"])
    if u.role not in OLYMPIAD_MANAGE_ROLES:
        return jsonify({"error": "Unauthorized"}), 403
    ps = (OlympiadParticipant.query.filter_by(olympiad_id=olympiad_id, finished=True)
          .order_by(OlympiadParticipant.score.desc()).all())
    return jsonify([{"rank": i+1, "user_id": p.user_id,
                     "user_name": p.user.name or "—", "email": p.user.email,
                     "score": p.score,
                     "finished_at": p.finished_at.isoformat() if p.finished_at else None}
                    for i, p in enumerate(ps)])


# Create olympiad page
@app.route("/createolympiad")
def create_olympiad_page():
    if not session.get("logged_in"): return redirect("/login")
    u = User.query.get(session["id"])
    if u.role not in OLYMPIAD_MANAGE_ROLES: return redirect("/")
    return render_template("create_olympiad.html", user=u)


@app.route("/api/olympiads", methods=["POST"])
@rate_limit(max_requests=5, window_seconds=60, action_name="create_olympiad")
def api_create_olympiad():
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    u = User.query.get(session["id"])
    if u.role not in OLYMPIAD_MANAGE_ROLES:
        return jsonify({"error": "Unauthorized"}), 403

    data  = request.get_json() or {}
    title = (data.get("title") or "").strip()
    desc  = (data.get("description") or "").strip()
    e_str = data.get("end_time")
    prize = (data.get("prize") or "").strip()
    icon  = (data.get("icon") or "🏆").strip()
    qs    = data.get("questions", [])

    if not title:
        return jsonify({"error": "title is required"}), 400
    if not qs:
        return jsonify({"error": "At least 1 question required"}), 400

    # start time = now (olympiad goes live immediately) - using configured timezone
    dp = datetime.now(get_app_timezone())

    # end_time is optional — if omitted, only admin can end the olympiad manually
    ep = None
    if e_str:
        try:
            ep = datetime.fromisoformat(e_str)

            # attach configured timezone if none exists
            if ep.tzinfo is None:
                ep = ep.replace(tzinfo=get_app_timezone())

        except Exception:
            return jsonify({"error": "Invalid end_time format"}), 400

        if ep <= dp:
            return jsonify({"error": "end_time must be in the future"}), 400
    # olympiad is ongoing immediately; becomes past when end_time passes
    initial = "ongoing"

    o = Olympiad(title=title, description=desc, date=dp, end_time=ep,
                 prize=prize, icon=icon, status=initial)
    db.session.add(o); db.session.flush()

    for idx, q in enumerate(qs):
        db.session.add(OlympiadQuestion(
            olympiad_id=o.id,
            question_text=q.get("text","").strip(),
            option_a=q.get("option_a","").strip(),
            option_b=q.get("option_b","").strip(),
            option_c=q.get("option_c","").strip() or None,
            option_d=q.get("option_d","").strip() or None,
            correct_option=q.get("correct_option","A").upper(),
            points=int(q.get("points",10)),
            order_num=idx+1,
        ))
    db.session.commit()
    return jsonify({"message": "Olympiad created", "id": o.id}), 201


@app.route("/api/olympiads/<int:olympiad_id>", methods=["DELETE"])
@rate_limit(max_requests=10, window_seconds=60, action_name="delete_olympiad")
def api_delete_olympiad(olympiad_id):
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    u = User.query.get(session["id"])
    if u.role not in OLYMPIAD_MANAGE_ROLES:
        return jsonify({"error": "Unauthorized"}), 403
    o = Olympiad.query.get_or_404(olympiad_id)
    for p in OlympiadParticipant.query.filter_by(olympiad_id=olympiad_id).all():
        OlympiadAnswer.query.filter_by(participant_id=p.id).delete()
        db.session.delete(p)
    OlympiadQuestion.query.filter_by(olympiad_id=olympiad_id).delete()
    OlympiadChatMessage.query.filter_by(olympiad_id=olympiad_id).delete()
    db.session.delete(o); db.session.commit()
    return jsonify({"message": "Olympiad deleted"}), 200
# =====================================================================
# ADD THIS AT THE BOTTOM OF app.py  (once, before if __name__=="__main__")
# =====================================================================
# start_olympiad_worker()

@app.route("/course/<int:course_id>")
def course_detail(course_id):
    """View course details"""
    course = Course.query.get(course_id)
    
    if not course:
        flash("Course not found", "error")
        return redirect("/Home")
    if not session.get("logged_in"):
        flash("Please log in to view course details", "error")
        return redirect("/login")
    if not course.verified:
        if not session.get("logged_in"):
            flash("This course is not published yet", "error")
            return redirect("/login")
        
        user = User.query.filter_by(id=session["id"]).first()
        user_permissions = premissionsrole.get(user.role, [])
        
        is_moderator = "*" in user_permissions or "accept_or_reject_create_course_request" in user_permissions
        is_owner = user.center_id == course.center_id
        
        if not (is_moderator or is_owner):
            flash("This course is not available yet", "error")
            return redirect("/Home")
    
    tabs = CourseTab.query.filter_by(course_id=course_id).order_by(CourseTab.order).all()
    videos = CourseVideo.query.filter_by(course_id=course_id).all()
    resources = CourseFile.query.filter_by(course_id=course_id).all()
    
    video_resources = {}
                # check is user paid if need money for course
    if course.price > 0:
        user = User.query.filter_by(id=session["id"]).first()
        if not user:
            return jsonify({"error": "User not found"}), 404
                
        paiduser=PaidUserCourse.query.filter_by(user_id=user.id, course_id=course.id).first()
        if not paiduser:
            return abort(403, description="You need to purchase this course to access its content")
    for res in resources:
        if res.video_id not in video_resources:
            video_resources[res.video_id] = []
        video_resources[res.video_id].append(res)
    
    # Get comments and reviews
    comments = CourseComment.query.filter_by(course_id=course_id).order_by(CourseComment.timestamp.desc()).all()
    reviews = CourseReview.query.filter_by(course_id=course_id).order_by(CourseReview.timestamp.desc()).all()
    
    # Calculate average rating
    avg_rating = 0
    if reviews:
        avg_rating = sum([r.rating for r in reviews]) / len(reviews)
    
    course.views = (course.views or 0) + 1
    db.session.commit()
    # give points to user
    user = User.query.filter_by(id=session["id"]).first()
    if user:
        user.points += 5  # Award points for viewing a course
        db.session.commit()
    # badge for user who view course
    badge_name = "Course Explorer"
    badge_description = "Awarded for viewing courses and exploring content"
    givebadge(user.id, badge_name, badge_description)
    return render_template(
        "course_view.html", 
        course=course,
        tabs=tabs,
        videos=videos,
        video_resources=video_resources,
        resources=resources,
        comments=comments,
        reviews=reviews,
        avg_rating=avg_rating
    )

@app.route("/api/download-resource/<int:file_id>")
@rate_limit(max_requests=25, window_seconds=60, action_name='download_resource')
def download_resource(file_id):
    """Download a course resource file or video"""
    course_file = CourseFile.query.get(file_id)
    course_video = CourseVideo.query.get(file_id)
    user= User.query.filter_by(id=session.get("id")).first() if session.get("logged_in") else None
    if user.role not in ["admin", "manger", "headadmin", "owner"]:
        return jsonify({"error": "You don't have permission to download files"}), 403
    if course_file:
        if not os.path.exists(course_file.filepath):
            return jsonify({"error": "File has been deleted"}), 410
        
        try:
            return send_file(
                course_file.filepath,
                as_attachment=True,
                download_name=course_file.filename
            )
        except Exception as e:
            return jsonify({"error": f"Download failed: {str(e)}"}), 500
    
    if course_video:
        if not os.path.exists(course_video.video_url):
            return jsonify({"error": "Video has been deleted"}), 410
        
        try:
            return send_file(
                course_video.video_url,
                as_attachment=True,
                download_name=course_video.filename
            )
        except Exception as e:
            return jsonify({"error": f"Download failed: {str(e)}"}), 500
    
    return jsonify({"error": "File not found"}), 404

@app.route("/course-pending/<int:course_id>")
def course_pending(course_id):
    """Show pending submission confirmation page"""
    if not session.get("logged_in"):
        return redirect("/login")
    
    course = Course.query.get(course_id)
    if not course:
        return redirect("/Home")
    
    user = User.query.filter_by(id=session["id"]).first()
    
    return render_template("course_pending.html", course=course, user=user)

@app.route("/Tests")
def browse_tests():
    """Browse all published tests"""
    if not session.get("logged_in"):
        return redirect("/login")
    
    search = request.args.get("search", "")
    sort = request.args.get("sort", "newest")
    
    query = Test.query.filter_by(verified=True)
    
    if search:
        query = query.filter(Test.title.contains(search))
    
    if sort == "newest":
        tests = query.order_by(Test.id.desc()).all()
    elif sort == "popular":
        tests = query.order_by(Test.views.desc()).all()
    else:
        tests = query.all()
    
    return render_template("tests.html", tests=tests, search=search)


@app.route("/test/<int:test_id>")
def test_redirect(test_id):
    # Review the rating and what his star and lot's of info
    testinfo = Test.query.get(test_id)
    if not testinfo or not testinfo.verified:
        return render_template("404.html"), 404
    
    # Get all questions for this test
    questions = TestQuestion.query.filter_by(test_id=test_id).all()
    
    # Get average rating
    avg_rating = db.session.query(func.avg(TestRating.rating)).filter_by(test_id=test_id).scalar()
    
    # Get rating distribution (count of each star rating)
    rating_distribution = db.session.query(
        TestRating.rating,
        func.count(TestRating.id).label('count')
    ).filter_by(test_id=test_id).group_by(TestRating.rating).all()
    
    # Convert to dictionary for easier template access
    rating_counts = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
    total_ratings = 0
    
    for rating, count in rating_distribution:
        rating_counts[rating] = count
        total_ratings += count
    
    # Calculate percentages
    rating_percentages = {}
    for stars in range(1, 6):
        if total_ratings > 0:
            rating_percentages[stars] = (rating_counts[stars] / total_ratings) * 100
        else:
            rating_percentages[stars] = 0
    
    # Increment view count
    testinfo.views = (testinfo.views or 0) + 1
    try:
        db.session.commit()
    except:
        db.session.rollback()
    # get ratings and user who writed ratingand message
    ratings = TestRating.query.filter_by(test_id=test_id).all()
    return render_template(
        "test_review.html",
        test=testinfo,
        questions=questions,
        avg_rating=avg_rating,
        rating_counts=rating_counts,
        rating_percentages=rating_percentages,
        total_ratings=total_ratings,
        ratings=ratings
    )
@app.route("/test/<int:test_id>/start")
def start_test(test_id):
    """Start taking a test"""
    if not session.get("logged_in"):
        return redirect("/login")
    
    user = User.query.filter_by(id=session["id"]).first()
    test = Test.query.get(test_id)
    
    if not test:
        return render_template("404.html"), 404
    
    if not test.verified:
        return render_template("404.html"), 404
    # give points to user for taking test if alardey has test taker badge we don't give him points
    badge_name = "Test Taker"
    badge_description = "Awarded for starting tests and quizzes"
    badge = Badges.query.filter_by(user_id=user.id, name=badge_name).first()
    if givebadge(user.id, badge_name, badge_description):
        user.points = (user.points or 0) + 10  # Award points for starting a test
        db.session.commit()
    
    # if points up to 100 give him a badge once
    # if user.points >= 2 and "Test Taker" not in user.badges:
    #     user.badges = (user.badges or "") + "Test Taker,"
    #     db.session.commit()


    # give level if user point 1000 >=
    if user.points >= 1000:
        #give level
        user.level = (user.level or 1) + 1
        user.points = 0  # reset points after leveling up
    # Increment views
    test.views = (test.views or 0) + 1
    db.session.commit()
    
    # Get questions for the test
    questions = TestQuestion.query.filter_by(test_id=test_id).all()
    
    # Convert questions to JSON-serializable format
    questions_data = [{
        "id": q.id,
        "question_text": q.question_text,
        "options": q.options,
        "correct_option": q.correct_option,
        "test_id": q.test_id,
        "is_multiple": q.is_multiple
    } for q in questions]
    
    return render_template("take_test.html", test=test, questions=questions_data, user=user)

@app.route("/createtests")
def create_test():
    """Create a new test"""
    if not session.get("logged_in"):
        return redirect("/login")
    
    user = User.query.filter_by(id=session["id"]).first()
    # Only center role and above can create tests
    if user.role not in ["center", "manger", "headadmin", "owner"]:
        return redirect("/Tests")
    
    if not user.center_id:
        return redirect("/createcenter")

    return render_template("create_test.html", user=user)

@app.route("/sendedreqtest")
def sent_test_requests():
    """View user's submitted test requests"""
    if not session.get("logged_in"):
        return redirect("/login")
    
    user = User.query.filter_by(id=session["id"]).first()
    requests = TestRequest.query.filter_by(user_id=user.id).all()
    
    return render_template("sent_test_requests.html", requests=requests, user=user)

@app.route("/api/get-user-test-requests")
def get_user_test_requests():
    """Get current user's submitted test requests"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    
    user = User.query.filter_by(id=session["id"]).first()
    requests = TestRequest.query.filter_by(user_id=user.id).all()
    
    return jsonify([{
        "id": req.id,
        "test_id": req.test_id,
        "test_title": req.test.title,
        "status": req.status,
        "submitted_at": req.submitted_at.isoformat(),
        "reviewed_at": req.reviewed_at.isoformat() if req.reviewed_at else None,
        "rejection_reason": req.rejection_reason,
        "questions_count": len(req.test.questions)
    } for req in requests])

@app.route("/api/create-test-request", methods=["POST"])
@rate_limit(max_requests=1, window_seconds=100, action_name='create_test')
def create_test_request():
    """Submit a test for moderation"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    
    user = User.query.filter_by(id=session["id"]).first()
    if not user.center_id:
        return jsonify({"error": "You must have a center"}), 403
    
    data = request.get_json()
    title = data.get("title")
    description = data.get("description")
    questions = data.get("questions", [])
    
    # Check for duplicate request - user can only submit same test once
    existing_test = Test.query.filter_by(title=title, center_id=user.center_id).first()
    if existing_test:
        existing_request = TestRequest.query.filter_by(test_id=existing_test.id, user_id=user.id).first()
        if existing_request:
            return jsonify({"error": "You have already submitted a request for this test. You can only submit the same test once."}), 400

    
    if not title or len(questions) < 2:
        return jsonify({"error": "Title and at least 2 questions required"}), 400
    
    # Create test
    new_test = Test(
        title=title,
        description=description,
        center_id=int(user.center_id),
        verified=False
    )
    db.session.add(new_test)
    db.session.flush()
    
    # Add questions
    for q in questions:
        options_list = [opt.strip() for opt in q.get("options", [])]
        options_str = ",".join(options_list)
        correct_answer = q.get("correct_answer", "").strip()
        is_multiple = q.get("is_multiple", False)
        
        # Validate multiple-answer questions
        if is_multiple:
            answer_parts = [a.strip() for a in correct_answer.split(",")]
            for ans in answer_parts:
                if ans not in options_list:
                    db.session.rollback()
                    return jsonify({"error": f"Answer '{ans}' not found in options for question '{q.get('text', '')}'"}), 400
        else:
            # For single-answer questions, ensure answer is in options
            if correct_answer not in options_list:
                db.session.rollback()
                return jsonify({"error": f"Correct answer '{correct_answer}' not found in options"}), 400
        
        new_question = TestQuestion(
            question_text=q.get("text", ""),
            options=options_str,
            correct_option=correct_answer,
            test_id=new_test.id,
            is_multiple=is_multiple
        )
        db.session.add(new_question)
    
    db.session.commit()
    
    # Create moderation request
    test_request = TestRequest(
        test_id=new_test.id,
        center_id=int(user.center_id),
        user_id=user.id,
        status="pending"
    )
    db.session.add(test_request)
    db.session.commit()
    # give badge for user who create test
    badge_name = "Test Creator"
    badge_description = "Awarded for creating and submitting tests for review"
    givebadge(user.id, badge_name, badge_description)
    

    
    return jsonify({"message": "Test submitted for review", "test_id": new_test.id}), 201

@app.route("/api/save-test-result", methods=["POST"])
@rate_limit(max_requests=50, window_seconds=60, action_name='save_test_result')
def save_test_result():
    """Save test result after user completes test"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    
    user = User.query.filter_by(id=session["id"]).first()
    data = request.get_json()
    
    test_id = data.get("test_id")
    score = data.get("score")
    correct_answers = data.get("correct_answers")
    total_questions = data.get("total_questions")
    passed = data.get("passed")
    answers = data.get("answers", {})
    
    # Validate test exists
    test = Test.query.get(test_id)
    if not test:
        return jsonify({"error": "Test not found"}), 404
    
    # You can store this in a TestResult table if you want to track scores
    # For now, just acknowledge receipt
    # give Badge for passing test
    badge_name = "Test Master"
    badge_description = "Awarded for passed tests"
    if passed and givebadge(user.id, badge_name, badge_description):

        user.points = (user.points or 0) + 50  # Award points for passing a test
        db.session.commit()
    
    else:
        # Badge for taking test even if not passed

        if passed:
            user.points = (user.points or 0) + 20  # Award points for taking a test even if not passed
            db.session.commit()
        if not passed:
            badge_name = "Test Taker"
            badge_description = "Awarded for starting tests and quizzes"
            givebadge(user.id, badge_name, badge_description)

            user.points = (user.points or 0) + 5  # Award points for taking a test even if not passed
            db.session.commit()
    return jsonify({
        "success": True,
        "message": "Test result saved",
        "score": score,
        "passed": passed
    }), 200

@app.route("/api/rate-test", methods=["POST"])
@rate_limit(max_requests=20, window_seconds=60, action_name='rate_test')
def rate_test():
    """Save user rating for a test"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    
    user = User.query.filter_by(id=session["id"]).first()
    data = request.get_json()
    
    test_id = data.get("test_id")
    rating = data.get("rating")  # 1-5
    review = data.get("review", "")
    
    if not test_id or not rating:
        return jsonify({"error": "Missing test_id or rating"}), 400
    
    if not (1 <= rating <= 5):
        return jsonify({"error": "Rating must be between 1 and 5"}), 400
    
    test = Test.query.get(test_id)
    if not test:
        return jsonify({"error": "Test not found"}), 404
    
    # Check if user already rated this test
    existing_rating = TestRating.query.filter_by(test_id=test_id, user_id=user.id).first()
    if existing_rating:
        # Update existing rating
        existing_rating.rating = rating
        existing_rating.review = review
        existing_rating.created_at = db.func.current_timestamp()
    else:
        # Create new rating
        new_rating = TestRating(
            test_id=test_id,
            user_id=user.id,
            rating=rating,
            review=review
        )
        db.session.add(new_rating)
    
    # Update test average rating
    all_ratings = TestRating.query.filter_by(test_id=test_id).all()
    if all_ratings:
        avg_rating = sum(r.rating for r in all_ratings) / len(all_ratings)
        test.stars = round(avg_rating)
    
    db.session.commit()
    
    return jsonify({
        "success": True,
        "message": "Rating saved successfully",
        "avg_rating": test.stars
    }), 200

@app.route("/api/get-test-rating/<int:test_id>")
def get_test_rating(test_id):
    """Get user's existing rating for a test"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    
    user = User.query.filter_by(id=session["id"]).first()
    rating = TestRating.query.filter_by(test_id=test_id, user_id=user.id).first()
    
    if rating:
        return jsonify({
            "rating": rating.rating,
            "review": rating.review,
            "has_rated": True
        })
    else:
        return jsonify({
            "rating": 0,
            "review": "",
            "has_rated": False
        })
@app.route("/api/reports", methods=["GET"])
def get_reports():
    """Get all reports - for managers"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    
    user = User.query.filter_by(id=session["id"]).first()
    if user.role not in ["manger", "headadmin", "owner"]:
        return jsonify({"error": "Unauthorized"}), 403
    
    reports = Report.query.order_by(Report.created_at.desc()).all()
    return jsonify([{
        "id": r.id,
        "reporter_name": r.reporter.name,
        "content_type": r.content_type,
        "content_id": r.content_id,
        "reason": r.reason,
        "description": r.description,
        "status": r.status,
        "created_at": r.created_at.isoformat()
    } for r in reports])
@app.route("/api/report", methods=["POST"])
@rate_limit(max_requests=10, window_seconds=300, action_name='report')
def submit_report():
    """Report a test or course"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    
    user = User.query.filter_by(id=session["id"]).first()
    data = request.get_json()
    
    content_type = data.get("type")  # 'test' or 'course'
    content_id = data.get("id")
    reason = data.get("reason")
    description = data.get("description")
    
    if content_type not in ["test", "course"]:
        return jsonify({"error": "Invalid content type"}), 400
    
    report = Report(
        reporter_id=user.id,
        content_type=content_type,
        content_id=content_id,
        reason=reason,
        description=description,
        status="open"
    )
    db.session.add(report)
    db.session.commit()
    
    return jsonify({"message": "Report submitted successfully"}), 201

@app.route("/api/get-pending-test-requests")
def get_pending_test_requests():
    """Get pending test moderation requests - for managers"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    
    user = User.query.filter_by(id=session["id"]).first()
    if user.role not in ["manger", "headadmin", "owner"]:
        return jsonify({"error": "Unauthorized"}), 403
    
    requests = TestRequest.query.filter_by(status="pending").all()
    return jsonify([{
        "id": req.id,
        "test_id": req.test_id,
        "test_title": req.test.title,
        "center_name": req.center.name,
        "user_name": req.submitter.name,
        "submitted_at": req.submitted_at.isoformat(),
        "questions_count": len(req.test.questions)
    } for req in requests])

@app.route("/api/approve-test/<int:request_id>", methods=["POST"])
@rate_limit(max_requests=20, window_seconds=60, action_name='approve_test')
def approve_test(request_id):
    """Approve a test"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    
    user = User.query.filter_by(id=session["id"]).first()
    if user.role not in ["manger", "headadmin", "owner"]:
        return jsonify({"error": "Unauthorized"}), 403
    
    test_req = TestRequest.query.get(request_id)
    if not test_req:
        return jsonify({"error": "Request not found"}), 404
    
    test = Test.query.get(test_req.test_id)
    test.verified = True
    test_req.status = "approved"
    test_req.reviewed_by = user.id
    test_req.reviewed_at = db.func.current_timestamp()
    
    db.session.commit()
    # add notifaction to the user
    notification = Notification(
        user_id=test_req.user_id,
        content=f"✅ Your test '{test.title}' has been approved and is now live!",
        read=False,
        type="success",
        timestamp=datetime.utcnow()
    )
    db.session.add(notification)
    db.session.commit()
    # add to staff stats
    existing_stats = StatsStaffs.query.filter_by(action="approve_test", userid=user.id).first()
    if existing_stats:
        existing_stats.howmany += 1
    else:
        new_stats = StatsStaffs(action="approve_test", howmany=1, userid=user.id)
        db.session.add(new_stats)
    db.session.commit()
    return jsonify({"message": "Test approved"}), 200

@app.route("/api/reject-test/<int:request_id>", methods=["POST"])
@rate_limit(max_requests=20, window_seconds=60, action_name='reject_test')
def reject_test(request_id):
    """Reject a test"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    
    user = User.query.filter_by(id=session["id"]).first()
    if user.role not in ["manger", "headadmin", "owner"]:
        return jsonify({"error": "Unauthorized"}), 403
    
    data = request.get_json()
    rejection_reason = data.get("reason", "No reason provided")
    
    test_req = TestRequest.query.get(request_id)
    if not test_req:
        return jsonify({"error": "Request not found"}), 404
    
    test_req.status = "rejected"
    test_req.reviewed_by = user.id
    test_req.reviewed_at = db.func.current_timestamp()
    test_req.rejection_reason = rejection_reason
    
    db.session.commit()
    #add notifaction
    notification = Notification(
        user_id=test_req.user_id,
        content=f"❌ Your test '{test_req.test.title}' was rejected. Reason: {rejection_reason}",
        read=False,
        type="error",
        timestamp=datetime.utcnow()
    )
    db.session.add(notification)
    db.session.commit()
    # add to staff stats
    existing_stats = StatsStaffs.query.filter_by(action="reject_test", userid=user.id).first()
    if existing_stats:
        existing_stats.howmany += 1
    else:
        new_stats = StatsStaffs(action="reject_test", howmany=1, userid=user.id)
        db.session.add(new_stats)
    db.session.commit()
    
    return jsonify({"message": "Test rejected"}), 200


@app.route("/api/get-user-reports")
def get_user_reports():
    """Get current user's reports"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    
    user = User.query.filter_by(id=session["id"]).first()
    reports = Report.query.filter_by(reporter_id=user.id).order_by(Report.created_at.desc()).all()
    
    return jsonify([{
        "id": rep.id,
        "content_type": rep.content_type,
        "content_id": rep.content_id,
        "reason": rep.reason,
        "description": rep.description,
        "status": rep.status,
        "created_at": rep.created_at.isoformat()
    } for rep in reports])

@app.route("/api/update-report-status/<int:report_id>", methods=["POST"])
def update_report_status(report_id):
    """Update report status - for managers"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    
    user = User.query.filter_by(id=session["id"]).first()
    if user.role not in ["manger", "headadmin", "owner"]:
        return jsonify({"error": "Unauthorized"}), 403
    
    report = Report.query.get(report_id)
    if not report:
        return jsonify({"error": "Report not found"}), 404
    
    data = request.get_json()
    status = data.get("status", "open")
    
    report.status = status
    if status == "resolved":
        # notify reporter about resolution
        notification = Notification(
            user_id=report.reporter_id,
            content=f"✅ Your report about {report.content_type} ID {report.content_id} has been resolved.",
            read=False,
            type="success",
            timestamp=datetime.utcnow()
        )
        db.session.add(notification)
        # giving badge for user who report content
        badge_name = "Content Reporter"
        badge_description = "Awarded for reporting inappropriate content and helping keep the platform safe"
        givebadge(report.reporter_id, badge_name, badge_description)
        # give level 
        user_reporter = User.query.get(report.reporter_id)
        if user_reporter:
            user_reporter.points = (user_reporter.points or 0) + 20  # Award points for reporting content
            if givebadge(report.reporter_id, badge_name, badge_description):
                pass
            db.session.commit()
    elif status == "reviewed":
        notification = Notification(
            user_id=report.reporter_id,
            content=f"🔍 Your report about {report.content_type} ID {report.content_id} is under review by our team.",
            read=False,
            type="info",
            timestamp=datetime.utcnow()
        )
        db.session.add(notification)
    elif status == "rejected":
        notification = Notification(
            user_id=report.reporter_id,
            content=f"❌ Your report about {report.content_type} ID {report.content_id} was reviewed but no action was taken.",
            read=False,
            type="error",
            timestamp=datetime.utcnow()
        )
        db.session.add(notification)
    db.session.commit()

    
    return jsonify({"message": "Report status updated"}), 200


@app.route("/admin")
def admin():
    if not session.get("logged_in"):
        return redirect("/login")
    user = User.query.filter_by(id=session["id"]).first()
    if not user:
        session.clear()
        return redirect("/login")
    role_normalized = (user.role or "").lower()
    allowed_roles = {"headadmin", "owner"}
    if role_normalized in allowed_roles:
        permission_key = user.role if user.role in premissionsrole else role_normalized
        if role_normalized == "headadmin" and "HeadAdmin" in premissionsrole:
            permission_key = "headadmin"
        return render_template(
            "admin.html",
            info=get_info_admin_data(),
            premission=premissionsrole.get(permission_key, []),
            admin_user={
                "id": user.id,
                "name": user.name,
                "email": user.email,
                "role": user.role
            }
        )
    return redirect("/")

# ==================== ADMIN API ENDPOINTS ====================

@app.route("/api/delete-center/<int:center_id>", methods=["DELETE"])
def delete_center(center_id):
    """Delete a center"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    user = User.query.filter_by(id=session["id"]).first()
    if not user or user.role not in ["headadmin", "owner"]:
        return jsonify({"error": "Not authorized"}), 403
    center = Center.query.get(center_id)
    if not center:
        return jsonify({"error": "Center not found"}), 404
    db.session.delete(center)
    db.session.commit()
    return jsonify({"success": True, "message": "Center deleted"}), 200

@app.route("/api/delete-user/<int:user_id>", methods=["DELETE"])
def delete_user(user_id):
    """Delete a user"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    user = User.query.filter_by(id=session["id"]).first()
    if not user or user.role not in ["headadmin", "owner"]:
        return jsonify({"error": "Not authorized"}), 403
    target_user = User.query.get(user_id)
    if not target_user:
        return jsonify({"error": "User not found"}), 404
    db.session.delete(target_user)
    db.session.commit()
    return jsonify({"success": True, "message": "User deleted"}), 200

@app.route("/api/update-user/<int:user_id>", methods=["POST"])
def update_user(user_id):
    """Update user details"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    user = User.query.filter_by(id=session["id"]).first()
    if not user or user.role not in ["headadmin", "owner"]:
        return jsonify({"error": "Not authorized"}), 403
    target_user = User.query.get(user_id)
    if not target_user:
        return jsonify({"error": "User not found"}), 404
    data = request.get_json()
    if "name" in data:
        target_user.name = data["name"]
    if "role" in data:
        target_user.role = data["role"]
    db.session.commit()
    return jsonify({"success": True, "message": "User updated"}), 200

@app.route("/api/verify-center/<int:center_id>", methods=["POST"])
def verify_center(center_id):
    """Verify/approve a center"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    user = User.query.filter_by(id=session["id"]).first()
    if not user or user.role not in ["headadmin", "owner"]:
        return jsonify({"error": "Not authorized"}), 403
    center = Center.query.get(center_id)
    if not center:
        return jsonify({"error": "Center not found"}), 404
    center.verified = True
    db.session.commit()
    return jsonify({"success": True, "message": "Center verified"}), 200

@app.route("/api/verify-course/<int:course_id>", methods=["POST"])
def verify_course(course_id):
    """Verify/approve a course"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    user = User.query.filter_by(id=session["id"]).first()
    if not user or user.role not in ["headadmin", "owner"]:
        return jsonify({"error": "Not authorized"}), 403
    course = Course.query.get(course_id)
    if not course:
        return jsonify({"error": "Course not found"}), 404
    course.status = "approved"
    course.verified = True
    db.session.commit()
    return jsonify({"success": True, "message": "Course verified"}), 200

@app.route("/api/payments", methods=["GET"])
def get_payments():
    """Get payment statistics"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    user = User.query.filter_by(id=session["id"]).first()
    if not user or user.role not in ["headadmin", "owner"]:
        return jsonify({"error": "Not authorized"}), 403
    return jsonify({
        "total_revenue": 0,
        "pending_payments": 0,
        "completed_payments": 0,
        "failed_payments": 0
    }), 200

@app.route("/api/approvals", methods=["GET"])
def get_approvals():
    """Get pending approvals"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    user = User.query.filter_by(id=session["id"]).first()
    if not user or user.role not in ["headadmin", "owner"]:
        return jsonify({"error": "Not authorized"}), 403
    pending_centers = PendingRequetsForCenterRole.query.all()
    pending_courses = PendingRequetsForCreateCourse.query.all()
    return jsonify({
        "pending_centers": len(pending_centers),
        "pending_courses": len(pending_courses),
        "total_pending": len(pending_centers) + len(pending_courses)
    }), 200

@app.route("/api/approve-center-request/<int:request_id>", methods=["POST"])
def approve_center_request(request_id):
    """Approve a center role request"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    user = User.query.filter_by(id=session["id"]).first()
    if not user or user.role not in ["headadmin", "owner"]:
        return jsonify({"error": "Not authorized"}), 403
    pending_req = PendingRequetsForCenterRole.query.get(request_id)
    if not pending_req:
        return jsonify({"error": "Request not found"}), 404
    target_user = User.query.get(pending_req.user_id)
    if target_user:
        target_user.role = pending_req.role
        db.session.delete(pending_req)
        db.session.commit()
    return jsonify({"success": True, "message": "Request approved"}), 200

@app.route("/api/reject-center-request/<int:request_id>", methods=["POST"])
def reject_center_request(request_id):
    """Reject a center role request"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    user = User.query.filter_by(id=session["id"]).first()
    if not user or user.role not in ["headadmin", "owner"]:
        return jsonify({"error": "Not authorized"}), 403
    pending_req = PendingRequetsForCenterRole.query.get(request_id)
    if not pending_req:
        return jsonify({"error": "Request not found"}), 404
    db.session.delete(pending_req)
    db.session.commit()
    return jsonify({"success": True, "message": "Request rejected"}), 200

@app.route("/api/approve-olympiad/<int:olympiad_id>", methods=["POST"])
def approve_olympiad(olympiad_id):
    """Approve an olympiad"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    user = User.query.filter_by(id=session["id"]).first()
    if not user or user.role not in ["headadmin", "owner"]:
        return jsonify({"error": "Not authorized"}), 403
    olympiad = Olympiad.query.get(olympiad_id)
    if not olympiad:
        return jsonify({"error": "Olympiad not found"}), 404
    olympiad.status = "approved"
    db.session.commit()
    return jsonify({"success": True, "message": "Olympiad approved"}), 200

@app.route("/api/reject-olympiad/<int:olympiad_id>", methods=["POST"])
def reject_olympiad(olympiad_id):
    """Reject an olympiad"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    user = User.query.filter_by(id=session["id"]).first()
    if not user or user.role not in ["headadmin", "owner"]:
        return jsonify({"error": "Not authorized"}), 403
    olympiad = Olympiad.query.get(olympiad_id)
    if not olympiad:
        return jsonify({"error": "Olympiad not found"}), 404
    db.session.delete(olympiad)
    db.session.commit()
    return jsonify({"success": True, "message": "Olympiad rejected"}), 200



@app.route("/api/report", methods=["POST"])
@rate_limit(max_requests=10, window_seconds=300, action_name='report_content')
def report_content():
    """Submit a new report for content"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    
    user = User.query.filter_by(id=session["id"]).first()
    data = request.get_json()
    
    content_type = data.get("content_type")  # 'test' or 'course'
    content_id = data.get("content_id")
    reason = data.get("reason")
    description = data.get("description", "")
    
    if not all([content_type, content_id, reason]):
        return jsonify({"error": "Missing required fields"}), 400
    
    if content_type not in ["test", "course"]:
        return jsonify({"error": "Invalid content type"}), 400
    
    # Check if content exists
    if content_type == "test":
        content = Test.query.get(content_id)
    else:
        content = Course.query.get(content_id)
    
    if not content:
        return jsonify({"error": "Content not found"}), 404
    
    # Create report
    report = Report(
        reporter_id=user.id,
        content_type=content_type,
        content_id=content_id,
        reason=reason,
        description=description,
        status="open"
    )
    
    db.session.add(report)
    db.session.commit()
    
    return jsonify({"success": True, "message": "Report submitted successfully"}), 200


# ==================== SUPPORT ROUTES ====================

@app.route("/api/support-tickets", methods=["GET"])
def get_support_tickets():
    """Get all support tickets (for managers)"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    
    user = User.query.filter_by(id=session["id"]).first()
    if not user or user.role not in ["admin", "manger", "headadmin", "owner"]:
        return jsonify({"error": "Not authorized"}), 403
    
    status_filter = request.args.get("status")
    tickets = SupportRequest.query.all()
    
    if status_filter:
        tickets = [t for t in tickets if t.status == status_filter]
    
    result = []
    for ticket in tickets:
        result.append({
            "id": ticket.id,
            "user_id": ticket.user_id,
            "user_name": ticket.user.name,
            "user_email": ticket.user.email,
            "subject": ticket.subject,
            "message": ticket.message,
            "status": ticket.status,
            "priority": ticket.priority,
            "category": ticket.category,
            "created_at": ticket.created_at.isoformat() if ticket.created_at else None,
            "updated_at": ticket.updated_at.isoformat() if ticket.updated_at else None,
            "assigned_to": ticket.assigned_to,
            "response_count": len(ticket.responses)
        })
    
    return jsonify(result)


@app.route("/api/my-support-tickets", methods=["GET"])
def get_my_support_tickets():
    """Get user's own support tickets"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    
    user_id = session["id"]
    tickets = SupportRequest.query.filter_by(user_id=user_id).all()
    
    result = []
    for ticket in tickets:
        responses_data = []
        for response in ticket.responses:
            responses_data.append({
                "id": response.id,
                "responder": response.responder.name,
                "responder_role": response.responder.role,
                "message": response.message,
                "is_internal": response.is_internal,
                "created_at": response.created_at.isoformat() if response.created_at else None
            })
        
        result.append({
            "id": ticket.id,
            "subject": ticket.subject,
            "message": ticket.message,
            "status": ticket.status,
            "priority": ticket.priority,
            "category": ticket.category,
            "created_at": ticket.created_at.isoformat() if ticket.created_at else None,
            "updated_at": ticket.updated_at.isoformat() if ticket.updated_at else None,
            "responses": responses_data
        })
    
    return jsonify(result)

@app.route("/api/support-ticket/<int:ticket_id>", methods=["GET"])
def get_support_ticket(ticket_id):
    """Get a single support ticket with all responses"""

    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401

    user_id = session.get("id")
    if not user_id:
        return jsonify({"error": "Invalid session"}), 401

    user = User.query.get(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404

    ticket = db.session.get(SupportRequest, ticket_id)
    if not ticket:
        return jsonify({"error": "Ticket not found"}), 404

    is_manager = user.role in ["admin", "manger", "headadmin", "owner"]
    is_owner = ticket.user_id == user.id

    if not (is_manager or is_owner):
        return jsonify({"error": "Not authorized"}), 403

    responses_data = []
    for response in ticket.responses:

        # hide internal notes from normal users
        if response.is_internal and not is_manager:
            continue

        responder = response.responder

        responses_data.append({
            "id": response.id,
            "responder": responder.name if responder else "Unknown",
            "responder_role": responder.role if responder else None,
            "message": response.message,
            "is_internal": response.is_internal,
            "created_at": response.created_at.isoformat() if response.created_at else None
        })

    return jsonify({
        "id": ticket.id,
        "user_id": ticket.user_id,
        "user_name": ticket.user.name if ticket.user else None,
        "user_email": ticket.user.email if ticket.user else None,
        "subject": ticket.subject,
        "message": ticket.message,
        "status": ticket.status,
        "priority": ticket.priority,
        "category": ticket.category,
        "created_at": ticket.created_at.isoformat() if ticket.created_at else None,
        "updated_at": ticket.updated_at.isoformat() if ticket.updated_at else None,
        "assigned_to": ticket.assigned_to,
        "responses": responses_data
    })

@app.route("/api/create-support-ticket", methods=["POST"])
@rate_limit(max_requests=5, window_seconds=3600, action_name='create_support_ticket')
def create_support_ticket():
    """Create a new support ticket"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    
    data = request.get_json()
    subject = data.get("subject", "").strip()
    message = data.get("message", "").strip()
    priority = data.get("priority", "medium")
    category = data.get("category", "other")
    
    if not subject or not message:
        return jsonify({"error": "Subject and message are required"}), 400
    
    if priority not in ["low", "medium", "high", "urgent"]:
        priority = "medium"
    
    if category not in ["bug", "feature", "billing", "account", "other"]:
        category = "other"
    
    try:
        ticket = SupportRequest(
            user_id=session["id"],
            subject=subject,
            message=message,
            priority=priority,
            category=category,
            status="open"
        )
        db.session.add(ticket)
        db.session.commit()
        
        return jsonify({
            "success": True,
            "ticket_id": ticket.id,
            "message": "Support ticket created successfully"
        }), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500


@app.route("/api/support-ticket/<int:ticket_id>/reply", methods=["POST"])
@rate_limit(max_requests=20, window_seconds=60, action_name='support_reply')
def reply_support_ticket(ticket_id):
    """Add a reply to a support ticket"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    
    ticket = SupportRequest.query.get(ticket_id)
    if not ticket:
        return jsonify({"error": "Ticket not found"}), 404
    
    user = User.query.filter_by(id=session["id"]).first()
    is_manager = user.role in ["admin", "manger", "headadmin", "owner"]
    is_owner = ticket.user_id == user.id
    
    if not (is_manager or is_owner):
        return jsonify({"error": "Not authorized"}), 403
    
    data = request.get_json()
    message = data.get("message", "").strip()
    is_internal = data.get("is_internal", False)
    
    # Only managers can mark as internal
    if is_internal and not is_manager:
        is_internal = False
    
    if not message:
        return jsonify({"error": "Message is required"}), 400
    
    try:
        response = SupportResponse(
            support_request_id=ticket_id,
            responder_id=session["id"],
            message=message,
            is_internal=is_internal
        )
        
        # Update ticket updated_at timestamp
        ticket.updated_at = get_current_time()
        
        db.session.add(response)
        db.session.commit()
        
        return jsonify({
            "success": True,
            "response_id": response.id,
            "message": "Reply added successfully"
        }), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500
@app.route("/api/support-ticket/<int:ticket_id>/status", methods=["POST"])
def update_support_ticket_status(ticket_id):
    """Update support ticket status (managers only)"""

    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401

    user_id = session.get("id")
    if not user_id:
        return jsonify({"error": "Invalid session"}), 401

    user = db.session.get(User, user_id)
    if not user or user.role not in ["manger", "headadmin", "owner"]:
        return jsonify({"error": "Not authorized"}), 403

    ticket = db.session.get(SupportRequest, ticket_id)
    if not ticket:
        return jsonify({"error": "Ticket not found"}), 404

    data = request.get_json(silent=True) or {}

    new_status = data.get("status")
    assigned_to = data.get("assigned_to")

    allowed_status = ["open", "in-progress", "resolved", "closed"]

    if new_status:
        if new_status not in allowed_status:
            return jsonify({"error": "Invalid status"}), 400
        ticket.status = new_status

    if assigned_to is not None:
        ticket.assigned_to = assigned_to

    ticket.updated_at = get_current_time()

    try:
        db.session.commit()
        return jsonify({
            "success": True,
            "message": "Ticket updated successfully",
            "ticket_id": ticket.id,
            "status": ticket.status
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500
@app.route("/api/support-stats", methods=["GET"])
def get_support_stats():
    """Get support system statistics (managers only)"""
    if not session.get("logged_in"):
        return jsonify({"error": "Not logged in"}), 401
    
    user = User.query.filter_by(id=session["id"]).first()
    if not user or user.role not in ["admin", "manger", "headadmin", "owner"]:
        return jsonify({"error": "Not authorized"}), 403
    
    all_tickets = SupportRequest.query.all()
    
    stats = {
        "total": len(all_tickets),
        "open": len([t for t in all_tickets if t.status == "open"]),
        "in_progress": len([t for t in all_tickets if t.status == "in-progress"]),
        "resolved": len([t for t in all_tickets if t.status == "resolved"]),
        "closed": len([t for t in all_tickets if t.status == "closed"]),
        "urgent": len([t for t in all_tickets if t.priority == "urgent"]),
        "by_category": {}
    }
    
    # Count by category
    for ticket in all_tickets:
        cat = ticket.category or "other"
        stats["by_category"][cat] = stats["by_category"].get(cat, 0) + 1
    
    return jsonify(stats)


@app.route("/support")
def support_page():
    """Support page for users"""
    if not session.get("logged_in"):
        return redirect("/login")
    
    user = User.query.filter_by(id=session["id"]).first()
    return render_template("support.html", user=user)


@app.route("/Courses")
def courses_browse():
    """Browse all published courses"""
    if not session.get("logged_in"):
        return redirect("/login")
    
    category = request.args.get("category", "all")
    level = request.args.get("level", "all")
    search = request.args.get("search", "")
    sort = request.args.get("sort", "newest")
    
    query = Course.query.filter_by(verified=True)
    
    if category != "all":
        query = query.filter_by(category=category)
    
    if level != "all":
        query = query.filter_by(level=level)
    
    if search:
        query = query.filter(
            db.or_(
                Course.title.ilike(f"%{search}%"),
                Course.description.ilike(f"%{search}%")
            )
        )
    
    if sort == "newest":
        query = query.order_by(Course.created_at.desc())
    elif sort == "popular":
        query = query.order_by(Course.views.desc())
    elif sort == "rating":
        query = query.order_by(Course.stars.desc())
    elif sort == "price-low":
        query = query.order_by(Course.price.asc())
    elif sort == "price-high":
        query = query.order_by(Course.price.desc())
    
    page = request.args.get("page", 1, type=int)
    courses = query.paginate(page=page, per_page=12)
    
    return render_template("courses_browse.html", 
                         courses=courses, 
                         category=category, 
                         level=level,
                         search=search,
                         sort=sort)

@app.route("/course/pay/<int:course_id>")
def course_pay(course_id):
    if not session.get("logged_in"):
        return redirect("/login")
    
    course = Course.query.get_or_404(course_id)
    user = User.query.get(session["id"])
    
    # Check if already purchased
    is_purchased = PaidUserCourse.query.filter_by(user_id=user.id, course_id=course_id).first() is not None
    
    return render_template("course_pay.html", course=course, user=user, is_purchased=is_purchased)
# ==================== MAIN PAGE ROUTES ====================

@app.route("/")
def index():
    if session.get("logged_in"):
        ip_check = check_ip_consistency()
        if ip_check:
            return ip_check
        user = User.query.filter_by(id=session.get("id")).first()
        view_page = ViewedPagependingCenter.query.filter_by(user_id=session["id"], page_name="recommendationsq").first()
        if not view_page:
            return redirect("/recommendationsq")
        session["role"] = user.role 
        return render_template("index.html", user=user.name, role=user.role, email=user.email)
    return redirect("/login")

@app.route("/Home")
def home():
    if session.get("logged_in"):
        ip_check = check_ip_consistency()
        if ip_check:
            return ip_check
        user = User.query.filter_by(id=session.get("id")).first()
        view_page = ViewedPagependingCenter.query.filter_by(user_id=session["id"], page_name="recommendationsq").first()
        if not view_page:
            return redirect("/recommendationsq")
        session["role"] = user.role 
        return render_template("index.html", user=user.name, role=user.role, email=user.email)
    return redirect("/login")

@app.route("/AI")
def ai():
    if session.get("logged_in"):
        ip_check = check_ip_consistency()
        if ip_check:
            return ip_check
        return render_template("AI.html")
    return redirect("/login")

@app.route("/Authors")
def authors():
    if session.get("logged_in"):
        ip_check = check_ip_consistency()
        if ip_check:
            return ip_check
        return render_template("Authors.html")
    return redirect("/login")

@app.route("/getinfo")
def getinfo():
    user = User.query.filter_by(id=session.get("id")).first() if session.get("id") else None
    if user:
        print([b.name for b in Badges.query.filter_by(user_id=user.id).all()])
    return jsonify({
        "id": session.get("id"),
        "email": session.get("email"),
        "logged_in": session.get("logged_in"),
        "ip_user": session.get("ip_user"),
        "role": user.role if user else None,
        "name": user.name if user else None,
        "language": user.language if user else "en",
        "theme": user.theme if user else "dark",
        # points and levels and badges (json format we don't have only onece badge we have many badges so we save them in database as comma separated values)
        "points": user.points if user else None,
        "level": user.level if user else None,
        "badges": [b.name for b in Badges.query.filter_by(user_id=user.id).all()] if user else []
    })
    

# In-memory game storage


# Chess piece move validation
PIECES = {
    'P': 'pawn', 'R': 'rook', 'N': 'knight', 'B': 'bishop', 'Q': 'queen', 'K': 'king',
    'p': 'pawn', 'r': 'rook', 'n': 'knight', 'b': 'bishop', 'q': 'queen', 'k': 'king'
}

def initial_board():
    board = [[None]*8 for _ in range(8)]
    # Black pieces
    board[0] = ['r','n','b','q','k','b','n','r']
    board[1] = ['p']*8
    # White pieces
    board[6] = ['P']*8
    board[7] = ['R','N','B','Q','K','B','N','R']
    return board

def board_to_str(board):
    return json.dumps(board)

def str_to_board(s):
    return json.loads(s)

def is_white(piece):
    return piece and piece.isupper()

def is_black(piece):
    return piece and piece.islower()

def in_bounds(r, c):
    return 0 <= r < 8 and 0 <= c < 8

def get_pseudo_moves(board, r, c, last_move=None, castling_rights=None):
    """Get pseudo-legal moves (ignoring check) for piece at (r,c)."""
    piece = board[r][c]
    if not piece:
        return []
    
    moves = []
    white = is_white(piece)
    p = piece.lower()
    
    if p == 'p':
        direction = -1 if white else 1
        start_row = 6 if white else 1
        # Forward move
        nr = r + direction
        if in_bounds(nr, c) and not board[nr][c]:
            moves.append((nr, c))
            # Double move from start
            if r == start_row and not board[r + 2*direction][c]:
                moves.append((r + 2*direction, c))
        # Captures
        for dc in [-1, 1]:
            nc = c + dc
            if in_bounds(nr, nc):
                if (white and is_black(board[nr][nc])) or (not white and is_white(board[nr][nc])):
                    moves.append((nr, nc))
                # En passant
                if last_move:
                    lp, lr1, lc1, lr2, lc2 = last_move
                    if lp.lower() == 'p' and abs(lr1 - lr2) == 2 and lr2 == r and lc2 == nc:
                        moves.append((nr, nc))
    
    elif p == 'r':
        for dr, dc in [(0,1),(0,-1),(1,0),(-1,0)]:
            nr, nc = r+dr, c+dc
            while in_bounds(nr, nc):
                if board[nr][nc]:
                    if (white and is_black(board[nr][nc])) or (not white and is_white(board[nr][nc])):
                        moves.append((nr, nc))
                    break
                moves.append((nr, nc))
                nr += dr; nc += dc
    
    elif p == 'n':
        for dr, dc in [(-2,-1),(-2,1),(-1,-2),(-1,2),(1,-2),(1,2),(2,-1),(2,1)]:
            nr, nc = r+dr, c+dc
            if in_bounds(nr, nc):
                if not board[nr][nc] or (white and is_black(board[nr][nc])) or (not white and is_white(board[nr][nc])):
                    moves.append((nr, nc))
    
    elif p == 'b':
        for dr, dc in [(1,1),(1,-1),(-1,1),(-1,-1)]:
            nr, nc = r+dr, c+dc
            while in_bounds(nr, nc):
                if board[nr][nc]:
                    if (white and is_black(board[nr][nc])) or (not white and is_white(board[nr][nc])):
                        moves.append((nr, nc))
                    break
                moves.append((nr, nc))
                nr += dr; nc += dc
    
    elif p == 'q':
        for dr, dc in [(0,1),(0,-1),(1,0),(-1,0),(1,1),(1,-1),(-1,1),(-1,-1)]:
            nr, nc = r+dr, c+dc
            while in_bounds(nr, nc):
                if board[nr][nc]:
                    if (white and is_black(board[nr][nc])) or (not white and is_white(board[nr][nc])):
                        moves.append((nr, nc))
                    break
                moves.append((nr, nc))
                nr += dr; nc += dc
    
    elif p == 'k':
        for dr in [-1,0,1]:
            for dc in [-1,0,1]:
                if dr == 0 and dc == 0:
                    continue
                nr, nc = r+dr, c+dc
                if in_bounds(nr, nc):
                    if not board[nr][nc] or (white and is_black(board[nr][nc])) or (not white and is_white(board[nr][nc])):
                        moves.append((nr, nc))
        # Castling
        if castling_rights:
            row = 7 if white else 0
            if r == row and c == 4:
                cr = castling_rights.get('white' if white else 'black', {})
                # Kingside
                if cr.get('kingside') and not board[row][5] and not board[row][6]:
                    if not is_square_attacked(board, row, 4, not white) and \
                       not is_square_attacked(board, row, 5, not white) and \
                       not is_square_attacked(board, row, 6, not white):
                        moves.append((row, 6))
                # Queenside
                if cr.get('queenside') and not board[row][3] and not board[row][2] and not board[row][1]:
                    if not is_square_attacked(board, row, 4, not white) and \
                       not is_square_attacked(board, row, 3, not white) and \
                       not is_square_attacked(board, row, 2, not white):
                        moves.append((row, 2))
    
    return moves

def is_square_attacked(board, r, c, by_white):
    """Check if square (r,c) is attacked by the given color."""
    for row in range(8):
        for col in range(8):
            piece = board[row][col]
            if not piece:
                continue
            if by_white and not is_white(piece):
                continue
            if not by_white and not is_black(piece):
                continue
            moves = get_pseudo_moves(board, row, col)
            if (r, c) in moves:
                return True
    return False

def find_king(board, white):
    king = 'K' if white else 'k'
    for r in range(8):
        for c in range(8):
            if board[r][c] == king:
                return (r, c)
    return None

def is_in_check(board, white):
    kr, kc = find_king(board, white)
    return is_square_attacked(board, kr, kc, not white)

def apply_move(board, r1, c1, r2, c2, promotion='q'):
    """Apply move and return new board."""
    import copy
    new_board = copy.deepcopy(board)
    piece = new_board[r1][c1]
    white = is_white(piece)
    
    # En passant capture
    if piece.lower() == 'p' and c1 != c2 and not new_board[r2][c2]:
        new_board[r1][c2] = None
    
    # Castling rook move
    if piece.lower() == 'k' and abs(c2 - c1) == 2:
        row = r1
        if c2 == 6:  # Kingside
            new_board[row][5] = new_board[row][7]
            new_board[row][7] = None
        elif c2 == 2:  # Queenside
            new_board[row][3] = new_board[row][0]
            new_board[row][0] = None
    
    new_board[r2][c2] = new_board[r1][c1]
    new_board[r1][c1] = None
    
    # Pawn promotion
    if piece.lower() == 'p' and (r2 == 0 or r2 == 7):
        new_board[r2][c2] = promotion.upper() if white else promotion.lower()
    
    return new_board

def get_legal_moves(board, r, c, last_move=None, castling_rights=None):
    """Get fully legal moves (not leaving king in check)."""
    piece = board[r][c]
    if not piece:
        return []
    white = is_white(piece)
    pseudo = get_pseudo_moves(board, r, c, last_move, castling_rights)
    legal = []
    for (nr, nc) in pseudo:
        new_board = apply_move(board, r, c, nr, nc)
        if not is_in_check(new_board, white):
            legal.append((nr, nc))
    return legal

def has_any_legal_moves(board, white, last_move=None, castling_rights=None):
    for r in range(8):
        for c in range(8):
            p = board[r][c]
            if p and is_white(p) == white:
                if get_legal_moves(board, r, c, last_move, castling_rights):
                    return True
    return False

def new_game():
    return {
        'id': str(uuid.uuid4())[:8],
        'board': initial_board(),
        'turn': 'white',
        'players': {},  # color -> player_id
        'status': 'waiting',  # waiting, active, finished
        'last_move': None,  # (piece, r1, c1, r2, c2)
        'castling_rights': {
            'white': {'kingside': True, 'queenside': True},
            'black': {'kingside': True, 'queenside': True}
        },
        'move_history': [],
        'result': None,
        'created': time.time(),
        'last_activity': time.time()
    }

def update_castling_rights(game, piece, r1, c1):
    cr = game['castling_rights']
    if piece == 'K':
        cr['white']['kingside'] = False
        cr['white']['queenside'] = False
    elif piece == 'k':
        cr['black']['kingside'] = False
        cr['black']['queenside'] = False
    elif piece == 'R':
        if r1 == 7 and c1 == 7: cr['white']['kingside'] = False
        if r1 == 7 and c1 == 0: cr['white']['queenside'] = False
    elif piece == 'r':
        if r1 == 0 and c1 == 7: cr['black']['kingside'] = False
        if r1 == 0 and c1 == 0: cr['black']['queenside'] = False
@app.route('/memorytest')
def memorytest():
    return render_template('memorytest.html')
@app.route('/speedtest')
def speedtest():
    return render_template('speedtest.html')
@app.route('/chess')
def chess():
    return render_template('chess.html')
@app.route('/sudoku')
def sudoku():
    return render_template('sudoku.html')
@app.route('/tictoe')
def tictoe():
    return render_template('tictoe.html')
@app.route('/maze')
def maze():
    return render_template('maze.html')
@app.route('/minesweeper')
def minesweeper():
    return render_template('minesweeper.html')
@app.route('/Games')
def games_page():
    return render_template('games.html')
@app.route('/api/game/create', methods=['POST'])
def create_game():
    with games_lock:
        game = new_game()
        player_id = str(uuid.uuid4())[:8]
        game['players']['white'] = player_id
        games[game['id']] = game
        return jsonify({
            'game_id': game['id'],
            'player_id': player_id,
            'color': 'white',
            'status': 'waiting'
        })

@app.route('/api/game/join/<game_id>', methods=['POST'])
def join_game(game_id):
    with games_lock:
        game = games.get(game_id)
        if not game:
            return jsonify({'error': 'Game not found'}), 404
        if 'black' in game['players']:
            return jsonify({'error': 'Game is full'}), 400
        player_id = str(uuid.uuid4())[:8]
        game['players']['black'] = player_id
        game['status'] = 'active'
        game['last_activity'] = time.time()
        return jsonify({
            'game_id': game_id,
            'player_id': player_id,
            'color': 'black',
            'status': 'active'
        })

@app.route('/api/game/<game_id>/state', methods=['GET'])
def get_state(game_id):
    with games_lock:
        game = games.get(game_id)
        if not game:
            return jsonify({'error': 'Game not found'}), 404
        return jsonify(game_state_response(game))

@app.route('/api/game/<game_id>/poll', methods=['GET'])
def poll_state(game_id):
    """Long-poll endpoint — waits up to 25s for a state change."""
    since = float(request.args.get('since', 0))
    deadline = time.time() + 25
    while time.time() < deadline:
        with games_lock:
            game = games.get(game_id)
            if not game:
                return jsonify({'error': 'Game not found'}), 404
            if game['last_activity'] > since:
                return jsonify(game_state_response(game))
        time.sleep(0.3)
    with games_lock:
        game = games.get(game_id)
        if not game:
            return jsonify({'error': 'Game not found'}), 404
        return jsonify(game_state_response(game))

@app.route('/api/game/<game_id>/moves', methods=['POST'])
def get_moves(game_id):
    data = request.json
    r, c = data['row'], data['col']
    with games_lock:
        game = games.get(game_id)
        if not game:
            return jsonify({'error': 'Game not found'}), 404
        moves = get_legal_moves(
            game['board'], r, c,
            game['last_move'],
            game['castling_rights']
        )
        return jsonify({'moves': moves})

@app.route('/api/game/<game_id>/move', methods=['POST'])
def make_move(game_id):
    data = request.json
    player_id = data.get('player_id')
    r1, c1, r2, c2 = data['from_row'], data['from_col'], data['to_row'], data['to_col']
    promotion = data.get('promotion', 'q')
    
    with games_lock:
        game = games.get(game_id)
        if not game:
            return jsonify({'error': 'Game not found'}), 404
        if game['status'] != 'active':
            return jsonify({'error': 'Game not active'}), 400
        
        color = game['turn']
        if game['players'].get(color) != player_id:
            return jsonify({'error': 'Not your turn'}), 403
        
        piece = game['board'][r1][c1]
        if not piece:
            return jsonify({'error': 'No piece there'}), 400
        if (color == 'white') != is_white(piece):
            return jsonify({'error': 'Not your piece'}), 400
        
        legal = get_legal_moves(game['board'], r1, c1, game['last_move'], game['castling_rights'])
        if (r2, c2) not in legal:
            return jsonify({'error': 'Illegal move'}), 400
        
        # Apply move
        game['board'] = apply_move(game['board'], r1, c1, r2, c2, promotion)
        update_castling_rights(game, piece, r1, c1)
        game['last_move'] = (piece, r1, c1, r2, c2)
        game['move_history'].append({'piece': piece, 'from': [r1,c1], 'to': [r2,c2]})
        game['turn'] = 'black' if color == 'white' else 'white'
        
        # Check game end
        next_white = game['turn'] == 'white'
        if not has_any_legal_moves(game['board'], next_white, game['last_move'], game['castling_rights']):
            if is_in_check(game['board'], next_white):
                game['status'] = 'finished'
                game['result'] = 'white' if color == 'white' else 'black'
            else:
                game['status'] = 'finished'
                game['result'] = 'draw'
        
        game['last_activity'] = time.time()
        return jsonify(game_state_response(game))

@app.route('/api/game/<game_id>/resign', methods=['POST'])
def resign(game_id):
    data = request.json
    player_id = data.get('player_id')
    with games_lock:
        game = games.get(game_id)
        if not game:
            return jsonify({'error': 'Game not found'}), 404
        for color, pid in game['players'].items():
            if pid == player_id:
                game['status'] = 'finished'
                game['result'] = 'black' if color == 'white' else 'white'
                game['last_activity'] = time.time()
                break
        return jsonify(game_state_response(game))

def game_state_response(game):
    return {
        'game_id': game['id'],
        'board': game['board'],
        'turn': game['turn'],
        'status': game['status'],
        'result': game['result'],
        'last_move': game['last_move'],
        'move_count': len(game['move_history']),
        'in_check': is_in_check(game['board'], game['turn'] == 'white') if game['status'] == 'active' else False,
        'last_activity': game['last_activity']
    }

@app.route('/api/games', methods=['GET'])
def list_games():
    with games_lock:
        waiting = [
            {'id': g['id'], 'created': g['created']}
            for g in games.values()
            if g['status'] == 'waiting'
        ]
        return jsonify({'games': waiting})

@app.route("/center/<id>")
def center(id):
    if session.get("logged_in"):
        ip_check = check_ip_consistency()
        if ip_check:
            return ip_check
        center = Center.query.filter_by(id=id).first()
        if not center:
            return redirect("/centers")

        # increment views
        center.views = (center.views or 0) + 1
        db.session.commit()

        tests = Test.query.filter_by(center_id=id).all()
        reels = Reals.query.filter_by(center_id=id).order_by(Reals.created_at.desc()).all()

        return render_template("center.html", center=center, tests=tests, reels=reels)
    return redirect("/login")

# ==================== ERROR HANDLERS ====================

@app.errorhandler(404)
def page_not_found(e):
    return render_template("404.html"), 404

@app.errorhandler(403)
def forbidden(e):
    return render_template("403.html", error=e), 403

@app.errorhandler(500)
def serverisdown(e):
    return render_template("500.html", error=e), 500

@app.route("/news")
def news_page():
    """News page for users"""
    if not session.get("logged_in"):
        return redirect("/login")
    
    user = User.query.filter_by(id=session["id"]).first()
    news_list = News.query.order_by(News.created_at.desc()).all()
    return render_template("news.html", user=user, news_list=news_list)

# ==================== APPLICATION STARTUP ====================

if __name__ == "__main__":
    
    with app.app_context():
        db.create_all()
    
        
        # Ensure video_id column exists in course_file table
        from sqlalchemy import inspect
        inspector = inspect(db.engine)
        cols = [c['name'] for c in inspector.get_columns('course_file')]
        if 'video_id' not in cols:
            try:
                with db.engine.connect() as conn:
                    conn.execute(db.text('ALTER TABLE course_file ADD COLUMN video_id INTEGER'))
                    conn.commit()
            except Exception as e:
                print(f"Note: Could not add video_id column (may already exist): {e}")

        # Ensure settings columns exist in user table
        cols_user = [c['name'] for c in inspector.get_columns('user')]
        with db.engine.connect() as conn:
            if 'language' not in cols_user:
                try:
                    conn.execute(db.text('ALTER TABLE user ADD COLUMN language TEXT DEFAULT "en"'))
                    conn.commit()
                except: pass
            if 'theme' not in cols_user:
                try:
                    conn.execute(db.text('ALTER TABLE user ADD COLUMN theme TEXT DEFAULT "dark"'))
                    conn.commit()
                except: pass
    start_olympiad_worker()
    app.run(debug=True, host="0.0.0.0", port=5000)
