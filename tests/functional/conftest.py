"""Browser setup, shared helpers, and a screenshot of every failed test."""
import os
import uuid

import pytest
from selenium import webdriver
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

APP_URL = os.environ["APP_URL"].rstrip("/")
REPORT_DIR = os.environ.get("REPORT_DIR", "/reports")
PASSWORD = "selenium-pass"


class Browser:
    """Thin wrapper so the tests read like user steps."""

    def __init__(self, driver):
        self.driver = driver

    def open(self, path="/"):
        self.driver.get(APP_URL + path)

    def text(self, element_id):
        return self.driver.find_element(By.ID, element_id).text

    def type(self, element_id, value):
        field = self.driver.find_element(By.ID, element_id)
        field.clear()
        field.send_keys(value)

    def click(self, element):
        """Click something that submits a form, then wait for the next page."""
        if isinstance(element, str):
            element = self.driver.find_element(By.ID, element)
        # Mark the current page; the mark is gone once a new page has loaded.
        # (Selenium's staleness_of can crash ChromeDriver's lookup mid-navigation.)
        self.driver.execute_script("window.previousPage = true")
        element.click()
        WebDriverWait(self.driver, 15, ignored_exceptions=[WebDriverException]).until(
            lambda d: d.execute_script(
                "return !window.previousPage && document.readyState === 'complete'"))

    def flash(self):
        return WebDriverWait(self.driver, 15).until(
            EC.visibility_of_element_located((By.CLASS_NAME, "flash"))
        ).text

    def submit_account(self, path, username, password):
        self.open(path)
        self.type("username", username)
        self.type("password", password)
        self.click("submit-btn")

    def add_task(self, title, course=""):
        self.type("title", title)
        self.type("course", course)
        self.click("add-btn")

    def task(self, title):
        """The list row for a task, or None when it is not shown."""
        rows = self.driver.find_elements(By.CSS_SELECTOR, f'li.task[data-title="{title}"]')
        return rows[0] if rows else None


@pytest.fixture
def browser():
    options = Options()
    options.binary_location = "/usr/bin/chromium"
    for arg in ("--headless=new", "--no-sandbox", "--disable-dev-shm-usage",
                "--window-size=1280,900"):
        options.add_argument(arg)
    driver = webdriver.Chrome(service=Service("/usr/bin/chromedriver"), options=options)
    yield Browser(driver)
    driver.quit()


@pytest.fixture
def new_username():
    return f"user-{uuid.uuid4().hex[:8]}"


@pytest.fixture
def signed_in(browser, new_username):
    """A browser that has registered and signed in as a fresh user."""
    browser.submit_account("/register", new_username, PASSWORD)
    browser.submit_account("/login", new_username, PASSWORD)
    assert browser.text("current-user") == new_username
    return browser


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    browser = item.funcargs.get("browser")
    if report.failed and browser:
        folder = os.path.join(REPORT_DIR, "screenshots")
        os.makedirs(folder, exist_ok=True)
        browser.driver.save_screenshot(os.path.join(folder, f"{item.name}.png"))
        from pytest_html import extras
        report.extras = getattr(report, "extras", []) + [
            extras.png(browser.driver.get_screenshot_as_base64())
        ]
