# import FastAPI router and form parameter helpers
from fastapi import APIRouter, Form, Request

# import session cookie constant and web dependencies
from app.auth.security import SESSION_COOKIE_NAME
from app.web.dependencies import (
    get_optional_user,
    get_services,
    redirect_with_message,
    render_page,
)


# router handling registration, login, logout, and account management
router = APIRouter(tags=["auth"])


# GET /login: display login form
@router.get("/login")
def login_page(request: Request):
    user = get_optional_user(request)
    if user is not None:
        return redirect_with_message("/", msg="You are already signed in.")
    return render_page(request, "login.html", {"active_nav": "login"})


# POST /login: authenticate credentials and set HTTP-only session cookie
@router.post("/login")
def login_submit(
    request: Request,
    email: str = Form(""),
    password: str = Form(""),
):
    services = get_services(request)
    try:
        auth_result = services.auth.login_user(email=email, password=password)
    except ValueError as exc:
        return render_page(
            request,
            "login.html",
            {
                "active_nav": "login",
                "form_email": email,
                "flash_err": str(exc),
            },
            status_code=400,
        )

    response = redirect_with_message("/", msg=f"Welcome back, {auth_result['user']['full_name']}!")
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=auth_result["cookie_value"],
        httponly=True,
        samesite="lax",
        max_age=7 * 24 * 3600,
    )
    return response


# GET /register: display new user registration form
@router.get("/register")
def register_page(request: Request):
    user = get_optional_user(request)
    if user is not None:
        return redirect_with_message("/", msg="You already have an active session.")
    return render_page(request, "register.html", {"active_nav": "register"})


# POST /register: create user account and automatically sign in
@router.post("/register")
def register_submit(
    request: Request,
    full_name: str = Form(""),
    email: str = Form(""),
    password: str = Form(""),
    confirm_password: str = Form(""),
    email_alerts_enabled: str = Form(""),
):
    services = get_services(request)
    alerts_on = str(email_alerts_enabled).lower() in ("true", "on", "1", "yes")
    try:
        services.auth.register_user(
            email=email,
            full_name=full_name,
            password=password,
            confirm_password=confirm_password,
            role="user",
            email_alerts_enabled=alerts_on,
        )
        auth_result = services.auth.login_user(email=email, password=password)
    except ValueError as exc:
        return render_page(
            request,
            "register.html",
            {
                "active_nav": "register",
                "form_name": full_name,
                "form_email": email,
                "flash_err": str(exc),
            },
            status_code=400,
        )

    response = redirect_with_message("/", msg="Account created successfully! Welcome to JobPulse.")
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=auth_result["cookie_value"],
        httponly=True,
        samesite="lax",
        max_age=7 * 24 * 3600,
    )
    return response


# POST /logout: delete server session and clear session cookie
@router.post("/logout")
def logout_submit(request: Request):
    services = get_services(request)
    cookie_val = request.cookies.get(SESSION_COOKIE_NAME)
    if cookie_val:
        services.auth.logout_cookie(cookie_val)
    response = redirect_with_message("/login", msg="You have been signed out.")
    response.delete_cookie(SESSION_COOKIE_NAME)
    return response


# GET /account: display user profile, password settings, and saved alert filters
@router.get("/account")
def account_page(request: Request):
    user = get_optional_user(request)
    if user is None:
        return redirect_with_message("/login", err="Please sign in to access Account Settings.")

    services = get_services(request)
    saved_filters = services.search.get_filters(user["email"])
    app_summary = services.lifecycle.get_application_summary(user["email"])
    return render_page(
        request,
        "account.html",
        {
            "active_nav": "account",
            "saved_filters": saved_filters,
            "app_summary": app_summary,
        },
    )


# POST /account/profile: update user's full name, email, and email alert toggle
@router.post("/account/profile")
def account_update_profile(
    request: Request,
    full_name: str = Form(""),
    email: str = Form(""),
    email_alerts_enabled: str = Form(""),
):
    user = get_optional_user(request)
    if user is None:
        return redirect_with_message("/login", err="Please sign in first.")

    services = get_services(request)
    alerts_on = str(email_alerts_enabled).lower() in ("true", "on", "1", "yes")
    try:
        services.auth.update_account(
            user_id=user["id"],
            full_name=full_name,
            email=email,
            email_alerts_enabled=alerts_on,
        )
        return redirect_with_message("/account", msg="Account profile updated.")
    except ValueError as exc:
        return redirect_with_message("/account", err=str(exc))


# POST /account/password: change the logged-in user's password
@router.post("/account/password")
def account_change_password(
    request: Request,
    current_password: str = Form(""),
    new_password: str = Form(""),
    confirm_password: str = Form(""),
):
    user = get_optional_user(request)
    if user is None:
        return redirect_with_message("/login", err="Please sign in first.")

    services = get_services(request)
    try:
        services.auth.change_password(
            user_id=user["id"],
            current_password=current_password,
            new_password=new_password,
            confirm_password=confirm_password,
        )
        return redirect_with_message("/account", msg="Password changed successfully.")
    except ValueError as exc:
        return redirect_with_message("/account", err=str(exc))
