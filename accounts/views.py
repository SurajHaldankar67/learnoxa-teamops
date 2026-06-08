from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib import messages
from core.services import log_action
from accounts.forms import UsernameChangeForm


@login_required
def home_redirect(request):

    return redirect("dashboard")


@login_required
def account_settings(request):
    user = request.user
    
    if request.method == "POST":
        if "save_username" in request.POST:
            old_username = user.username
            username_form = UsernameChangeForm(request.POST, user=user, instance=user)
            password_form = PasswordChangeForm(user=user)
            
            if username_form.is_valid():
                new_username = username_form.cleaned_data["username"]
                username_form.save()
                
                # Audit log entry for username change
                log_action(
                    action=f"User changed username: {old_username} -> {new_username}",
                    user=user,
                    target=new_username,
                    old_value=old_username,
                    new_value=new_username
                )
                
                messages.success(request, "Username updated successfully.")
                return redirect("account_settings")
                
        elif "change_password" in request.POST:
            username_form = UsernameChangeForm(user=user, instance=user)
            password_form = PasswordChangeForm(user=user, data=request.POST)
            
            if password_form.is_valid():
                password_form.save()
                
                # Keep user logged in after password update
                update_session_auth_hash(request, password_form.user)
                
                # Audit log entry for password change
                log_action(
                    action="User changed password.",
                    user=user,
                    target=user.username
                )
                
                messages.success(request, "Password changed successfully.")
                return redirect("account_settings")
        else:
            username_form = UsernameChangeForm(user=user, instance=user)
            password_form = PasswordChangeForm(user=user)
    else:
        username_form = UsernameChangeForm(user=user, instance=user)
        password_form = PasswordChangeForm(user=user)
        
    context = {
        "username_form": username_form,
        "password_form": password_form,
    }
    return render(request, "accounts/account_settings.html", context)

