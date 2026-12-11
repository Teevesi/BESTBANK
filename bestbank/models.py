from django.db import models
from django.contrib.auth.models import User
import secrets

def generate_account_number():
    return f"{secrets.randbelow(10**16):016d}"


class BankAccount(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    balance = models.DecimalField(max_digits=15, decimal_places=2)
    account_number = models.CharField(max_length=30)


    def __str__(self):
        return self.user.username


class Transaction(models.Model):
    sender = models.ForeignKey(
        BankAccount,
        on_delete=models.CASCADE,
        related_name="sent_transactions"
    )

    receiver = models.ForeignKey(
            BankAccount,
            on_delete=models.CASCADE,
            related_name="received_transactions"
        )

    amount = models.DecimalField(max_digits=15, decimal_places=2)
    date = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.sender} to {self.receiver}: {self.amount}"