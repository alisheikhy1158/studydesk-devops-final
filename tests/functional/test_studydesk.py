"""Functional tests: real user workflows through the browser, all services running."""
from selenium.webdriver.common.by import By

from conftest import PASSWORD


def test_signed_out_visitor_is_sent_to_login(browser):
    browser.open("/")
    assert browser.driver.current_url.endswith("/login")
    assert browser.text("page-title") == "Sign in"


def test_register_then_sign_in(browser, new_username):
    browser.submit_account("/register", new_username, PASSWORD)
    assert "Account created" in browser.flash()
    browser.submit_account("/login", new_username, PASSWORD)
    assert browser.text("page-title") == "My study tasks"
    assert browser.text("current-user") == new_username


def test_wrong_password_is_rejected(browser, new_username):
    browser.submit_account("/register", new_username, PASSWORD)
    browser.submit_account("/login", new_username, "not-the-password")
    assert "Wrong username or password" in browser.flash()


def test_duplicate_username_is_rejected(browser, new_username):
    browser.submit_account("/register", new_username, PASSWORD)
    browser.submit_account("/register", new_username, PASSWORD)
    assert "already taken" in browser.flash()


def test_added_task_is_stored(signed_in):
    signed_in.add_task("Finish lab report", "PDC")
    assert "Task added" in signed_in.flash()
    signed_in.open("/")  # a fresh load proves the task came from the database
    assert "PDC" in signed_in.task("Finish lab report").text
    assert signed_in.text("pending-count") == "1"


def test_task_without_title_is_rejected(signed_in):
    signed_in.add_task("")
    assert "Title is required" in signed_in.flash()
    assert signed_in.text("pending-count") == "0"


def test_mark_done_then_delete(signed_in):
    signed_in.add_task("Read chapter 4")
    signed_in.click(signed_in.task("Read chapter 4").find_element(By.CLASS_NAME, "toggle-btn"))
    assert signed_in.text("done-count") == "1"
    signed_in.click(signed_in.task("Read chapter 4").find_element(By.CLASS_NAME, "delete-btn"))
    assert "Task deleted" in signed_in.flash()
    assert signed_in.task("Read chapter 4") is None


def test_users_cannot_see_each_others_tasks(signed_in, new_username):
    signed_in.add_task("Private task")
    signed_in.click("logout-btn")
    other = new_username + "-b"
    signed_in.submit_account("/register", other, PASSWORD)
    signed_in.submit_account("/login", other, PASSWORD)
    assert signed_in.text("current-user") == other
    assert signed_in.task("Private task") is None
