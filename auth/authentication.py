def register_user(name: str, email: str, password: str, confirm: str) -> Tuple[bool, str]:
    name = (name or "").strip()
    email = (email or "").strip().lower()

    if not validate_name(name):
        return False, "Please enter your name (2-80 characters)."

    if not is_valid_email(email):
        return False, "Please enter a valid email address."

    if not validate_password(password):
        return False, "Password must contain at least 8 characters."

    if password != confirm:
        return False, "Passwords do not match."

    if db.create_user(name, email, hash_password(password), "user") is None:
        return False, "An account with this email already exists."

    logger.info("New user registered")
    return True, "Account created. You can now log in."
