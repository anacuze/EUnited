import re

from django.core import mail
from django.test import TestCase
from django.urls import reverse

from .models import University, User


class SignUpTests(TestCase):
    def setUp(self):
        University.objects.create(short_name="SUM", name="University of Mostar", email_domain="sum.ba")

    def signup(self, email):
        return self.client.post(reverse("accounts:signup"), {
            "first_name": "Ana", "last_name": "C", "email": email,
            "password1": "a-good-pass-123", "password2": "a-good-pass-123",
        })

    def test_non_university_email_rejected(self):
        response = self.signup("someone@gmail.com")
        self.assertContains(response, "Please use your university email")
        self.assertFalse(User.objects.exists())

    def test_signup_and_confirm(self):
        self.signup("ana@sum.ba")
        user = User.objects.get(email="ana@sum.ba")
        self.assertFalse(user.is_active)
        self.assertEqual(user.university.short_name, "SUM")
        link = re.search(r"https?://\S+", mail.outbox[0].body).group(0)
        self.client.get(link)
        user.refresh_from_db()
        self.assertTrue(user.is_active)

    def test_subdomain_email_accepted(self):
        self.signup("ana@fpmoz.sum.ba")
        self.assertTrue(User.objects.filter(email="ana@fpmoz.sum.ba").exists())

    def test_login_with_email(self):
        User.objects.create_user("luca@sum.ba", "a-good-pass-123")
        ok = self.client.login(username="luca@sum.ba", password="a-good-pass-123")
        self.assertTrue(ok)


class DeleteAccountTests(TestCase):
    def setUp(self):
        from pulse.models import Comment, Follow, Like, Post
        self.uni = University.objects.create(short_name="SUM", name="University of Mostar", email_domain="sum.ba")
        self.user = User.objects.create_user("ana@sum.ba", "a-good-pass-123", university=self.uni)
        self.other = User.objects.create_user("marko@sum.ba", "a-good-pass-123", university=self.uni)
        self.post = Post.objects.create(type="news", title="News", summary="S", university=self.uni,
                                        status="published", author=self.user)
        Comment.objects.create(post=self.post, author=self.user, body="Mine")
        Comment.objects.create(post=self.post, author=self.other, body="Theirs")
        Like.objects.create(user=self.user, post=self.post)
        Follow.objects.create(user=self.user, post=self.post)
        self.url = reverse("accounts:delete_account")

    def test_wrong_password_deletes_nothing(self):
        self.client.force_login(self.user)
        response = self.client.post(self.url, {"password": "nope"})
        self.assertContains(response, "That&#x27;s not your password.")
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())

    def test_deletes_the_account_and_its_data(self):
        from pulse.models import Comment, Follow, Like, Post
        self.client.force_login(self.user)
        page = self.client.get(self.url)
        self.assertContains(page, "your comments (1)")
        response = self.client.post(self.url, {"password": "a-good-pass-123"}, follow=True)
        self.assertContains(response, "Your account and your data have been deleted.")
        self.assertFalse(User.objects.filter(email="ana@sum.ba").exists())
        self.assertEqual(list(Comment.objects.values_list("body", flat=True)), ["Theirs"])
        self.assertFalse(Like.objects.exists() or Follow.objects.exists())
        self.assertIsNone(Post.objects.get(pk=self.post.pk).author)  # the post stays
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertEqual(mail.outbox[-1].to, ["ana@sum.ba"])
        self.assertIn("has been deleted", mail.outbox[-1].subject)

    def test_staff_accounts_ask_a_superadmin(self):
        for role in (User.Role.MODERATOR, User.Role.EDITOR, User.Role.SUPERADMIN):
            staff = User.objects.create_user(f"{role}@sum.ba", "a-good-pass-123", role=role)
            self.client.force_login(staff)
            self.assertContains(self.client.get(self.url), "ask a superadmin")
            self.client.post(self.url, {"password": "a-good-pass-123"})
            self.assertTrue(User.objects.filter(pk=staff.pk).exists())

    def test_login_required(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)

    def test_menu_link(self):
        self.client.force_login(self.user)
        self.assertContains(self.client.get(reverse("pulse:feed")), self.url)
