import sys
from pathlib import Path

import pytest
from playwright.sync_api import Error

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from checkin_browser import (
	CHECK_IN_HEADING_NAME,
	CHECK_IN_NOW_BUTTON_NAME,
	CHECKED_IN_BUTTON_NAME,
	LOGIN_BUTTON_NAME,
	PASSWORD_FIELD_NAME,
	USERNAME_FIELD_NAME,
	logout_session,
)


@pytest.mark.parametrize(
	('pattern', 'labels'),
	[
		(USERNAME_FIELD_NAME, ('用户名或电子邮件', 'Username or Email')),
		(PASSWORD_FIELD_NAME, ('密码', 'Password')),
		(LOGIN_BUTTON_NAME, ('登录', 'Sign in', 'Log in', 'Login')),
		(CHECK_IN_HEADING_NAME, ('每日签到', 'Daily Check-in')),
		(CHECKED_IN_BUTTON_NAME, ('已签到', 'Checked in', 'Already checked in today')),
		(CHECK_IN_NOW_BUTTON_NAME, ('立即签到', 'Check in now', 'Check-in now')),
	],
)
def test_accessible_names_match_chinese_and_english(pattern, labels):
	assert all(pattern.fullmatch(label) for label in labels)


class FakePage:
	def __init__(self, result):
		self.result = result
		self.script = None
		self.session_id = None

	def evaluate(self, script, session_id):
		self.script = script
		self.session_id = session_id
		return self.result


def test_logout_session_revokes_the_current_session():
	page = FakePage({'ok': True, 'status': 200})

	logout_session(page, 'session-id')

	assert "fetch('/api/user/auth/logout'" in page.script
	assert "method: 'POST'" in page.script
	assert "credentials: 'same-origin'" in page.script
	assert "'X-Auth-Session': sessionId" in page.script
	assert page.session_id == 'session-id'


def test_logout_session_fails_if_the_server_does_not_revoke_it():
	page = FakePage({'ok': False, 'status': 409})

	with pytest.raises(Error, match='注销登录会话失败，HTTP 409'):
		logout_session(page, 'session-id')
