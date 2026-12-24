import sys
from pathlib import Path

import pytest

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from checkin_browser import (
	CHECK_IN_HEADING_NAME,
	CHECK_IN_NOW_BUTTON_NAME,
	CHECKED_IN_BUTTON_NAME,
	LOGIN_BUTTON_NAME,
	PASSWORD_FIELD_NAME,
	USERNAME_FIELD_NAME,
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
