
import re

def is_valid_email(email):
    pattern = r'^[\w\.-]+@[\w\.-]+\.\w+$'
    return bool(re.match(pattern, email))

def validate_name(name):
    if not name or not name.strip():
        return False
    return len(name.strip()) >= 2

def validate_password(password):
    if not password:
        return False
    return len(password) >= 8
