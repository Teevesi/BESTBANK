from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction, connection
from django.conf import settings
from decimal import Decimal, InvalidOperation
from cryptography.fernet import Fernet
import logging

from .models import BankAccount, Transaction, generate_account_number

security_logger = logging.getLogger("security")

def index(request):
    return render(request, "index.html")

def login_view(request):
    if request.method == "POST":
        username = request.POST["username"]
        password = request.POST["password"]

        user = authenticate(
            request,
            username = username,
            password = password
        )

        if user is not None:
            login(request, user)
            return redirect("dashboard")
        else:
            # FLAW 5 - Flawed version: (no logging of failed login attempts)

            # FLAW 5 - Fixed version: (log failed login attempts)

            # security_logger.warning(
            #     "Failed login attempt for username: %s",
            #     username
            # )

            return render(request, "login.html", {
                "error": "Invalid username or password"
            })

    return render(request, "login.html")

def logout_view(request):
    logout(request)
    return redirect("index")

def register_view(request):
    if request.method == "POST":
        username = request.POST["username"]
        password = request.POST["password"]
        confirm_password = request.POST["confirm_password"]

        if password == confirm_password:

            # --------------------------------

            # FLAW 4 - FLawed version: (no password validation, users can use empty, short, common passwords)
            user = User.objects.create_user(
                username = username,
                password = password
            )

            # --------------------------------

            # FLAW 4 Fixed version: (using djangos build in password validation)
            # try:
            #     validate_password(password, user = User(username = username))
            # except ValidationError as error:
            #     return render(request, "register.html", {
            #         "error": error.messages
            #     })

            # user = User.objects.create_user(
            #     username = username,
            #     password = password
            # )

            # --------------------------------

            # --------------------------------

            # FLAW 2 - Flawed version: (account numbers are not encrypted)
            account_number = generate_account_number()

            BankAccount.objects.create(
                user = user,
                balance = 100,
                account_number = account_number
            )

            # --------------------------------

            # FLAW 2 - Fixed version: (account numbers encrypted, before storing in database)
            # account_number = generate_account_number()
            # encrypted_number = encrypt_account_number(account_number)
            
            # BankAccount.objects.create(
            #     user = user,
            #     balance = 100,
            #     account_number = encrypted_number
            # )

            # --------------------------------
            return redirect("login")

    return render(request, "register.html")

@login_required
def dashboard_view(request):
    account = BankAccount.objects.get(user = request.user)

    # --------------------------------

    # FLAW 2 - Flawed version:
    account_number = account.account_number

    # --------------------------------

    # FLAW 2 - Fixed version:
    #  account_number = decrypt_account_number(account.account_number)

    # --------------------------------

    return render(request, "dashboard.html", {
        "account": account,
        "account_number": account_number
    })

@login_required
def transaction_view(request):

    account = get_object_or_404(BankAccount, user = request.user)

    if request.method == "POST":
        recipient_id = request.POST.get("receiver")
        amount_input = request.POST.get("amount")

        # prevent invalid amount here
        try:
            amount = Decimal(amount_input)

            if not amount.is_finite() or amount <= 0:
                raise ValueError()

            if amount != amount.quantize(Decimal("0.01")):
                raise ValueError()
        except (InvalidOperation, ValueError, TypeError):
            messages.error(request, "Please enter a valid amount.")
            return redirect("transaction")

        # make sure user picks recipient
        if not recipient_id:
            messages.error(request, "Please select a recipient.")
            return redirect("transaction")

        try:

            with transaction.atomic():
                sender = BankAccount.objects.select_for_update().get(user = request.user)

                receiver = BankAccount.objects.select_for_update().get(id = recipient_id)

                # prevent sending to yourself, insufficient funds here

                if sender.pk == receiver.pk:
                    raise ValueError("Cannot transfer money to yourself.")

                if sender.balance < amount:
                    raise ValueError("Insufficient funds.")

                sender.balance -= amount
                receiver.balance += amount

                sender.save()
                receiver.save()

                Transaction.objects.create(
                    sender = sender,
                    receiver = receiver,
                    amount = amount
                )

            messages.success(request, "Transactions suffessful!")

        except BankAccount.DoesNotExist:
            messages.error(request, "Recipient account not found.")

        except ValueError as error:
            messages.error(request, str(error))

        except Exception:
            messages.error(request, "Unexpected error. Try again.")


        return redirect("transaction")

    

    recipients = BankAccount.objects.exclude(user = request.user).select_related("user")

    transactions = Transaction.objects.filter(
        sender = account
    ) | Transaction.objects.filter(
        receiver = account
    )

    transactions = transactions.select_related(
        "sender__user", "receiver__user"
    ).order_by("-date")

    return render(request, "transaction.html", {
        "account": account,
        "recipients": recipients,
        "transactions": transactions
    })

# --------------------------------

# FLAW 1 - Flawed version: (Anyone can acces anyones account details page.)

def account_details(request, account_id):
    account = get_object_or_404(
        BankAccount,
        id = account_id
    )

    return render(request, "account.html", {
        "account": account
    })
# --------------------------------

# # FLAW 1 - Fixed version: (This required login and checks that the accounts belongs to the logged in user.)

# @login_required
# def account_details(request, account_id):
#     account = get_object_or_404(
#         BankAccount,
#         id = account_id,
#         user = request.user
#     )

#     return render(request, "account.html",{
#         "account": account
#     })
# --------------------------------


def encrypt_account_number(number):
    fernet = Fernet(settings.ACCOUNT_ENCRYPTION_KEY)
    return fernet.encrypt(number.encode()).decode()

def decrypt_account_number(encrypted_number):
    fernet = Fernet(settings.ACCOUNT_ENCRYPTION_KEY)
    return fernet.decrypt(encrypted_number.encode()).decode()

@login_required
def transaction_search(request):

    account = get_object_or_404(
        BankAccount,
        user = request.user
    )

    results = []
    search_query = ""

    if request.method == "POST":
        search_query = request.POST.get("search_query", "")

        # --------------------------------

        # FLAW 3 - Flawed version: (user input directly into query = sql injection)

        query = (
            "SELECT * FROM bestbank_transaction "
            "WHERE sender_id = " + str(account.id) +
            " AND receiver_id IN ("
            "SELECT id FROM bestbank_bankaccount "
            "WHERE user_id IN ("
            "SELECT id FROM auth_user "
            "WHERE username LIKE '%" + search_query + "%'"
            "))"
        )

        print(query)

        with connection.cursor() as cursor:
            cursor.execute(query)
            results = cursor.fetchall()

        # --------------------------------

        # FLAW 3 - Fixed verion: (using parameterized queries to fix sql injection)

        # query = """
        #     SELECT * FROM bestbank_transaction
        #     WHERE sender_id = %s
        #     AND receiver_id IN (
        #         SELECT id FROM bestbank_bankaccount
        #         WHERE user_id IN (
        #             SELECT id FROM auth_user
        #             WHERE username LIKE %s
        #         )
        #     )
        # """
        
        # with connection.cursor() as cursor:
        #     cursor.execute(
        #         query,
        #         [account.id, f"%{search_query}%"]
        #     )
        #     results = cursor.fetchall()

        # --------------------------------

    return render(request, "transaction_search.html", {
        "results": results,
        "search_query": search_query
    })