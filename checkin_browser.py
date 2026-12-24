#!/usr/bin/env python3
"""Sign in and check in through the AnyRouter website."""

import os
import re
from urllib.parse import urlsplit

from playwright.sync_api import Browser, Error, Page, expect, sync_playwright

from utils.config import AccountConfig, load_accounts_config

ORIGIN = 'https://anyrouter.top'
SIGN_IN_URL = f'{ORIGIN}/sign-in'
PROFILE_URL = f'{ORIGIN}/profile'
USERNAME_FIELD_NAME = re.compile(r'^(?:用户名或电子邮件|Username or Email)$', re.IGNORECASE)
PASSWORD_FIELD_NAME = re.compile(r'^(?:密码|Password)$', re.IGNORECASE)
LOGIN_BUTTON_NAME = re.compile(r'^(?:登录|Sign in|Log in|Login)$', re.IGNORECASE)
CHECK_IN_HEADING_NAME = re.compile(r'^(?:每日签到|Daily Check-in)$', re.IGNORECASE)
CHECKED_IN_BUTTON_NAME = re.compile(r'^(?:已签到|Checked in|Already checked in today)$', re.IGNORECASE)
CHECK_IN_NOW_BUTTON_NAME = re.compile(r'^(?:立即签到|Check[- ]in now)$', re.IGNORECASE)


def check_in(browser: Browser, account: AccountConfig) -> str:
	stage = '创建登录页面'
	page = None
	try:
		with browser.new_context(locale='zh-CN') as context:
			page = context.new_page()
			page.goto(SIGN_IN_URL, wait_until='domcontentloaded')
			expect(page).to_have_url(SIGN_IN_URL, timeout=30000)
			stage = '定位用户名输入框'
			username_field = page.get_by_role('textbox', name=USERNAME_FIELD_NAME)
			username_field.fill(account.username)
			stage = '定位密码输入框'
			page.get_by_label(PASSWORD_FIELD_NAME).fill(account.password)
			stage = '提交登录表单'
			with page.expect_response(
				lambda response: urlsplit(response.url).path.endswith('/api/user/login'), timeout=30000
			) as login_response_info:
				page.get_by_role('button', name=LOGIN_BUTTON_NAME).click()
			login_response = login_response_info.value
			try:
				login_result = login_response.json()
			except Error:
				login_result = {}
			if not login_response.ok:
				message = login_result.get('message', '') if isinstance(login_result, dict) else ''
				message = str(message).replace(account.username, '<用户名>').replace(account.password, '<密码>')
				if isinstance(login_result, dict):
					code = login_result.get('code') or login_result.get('message_key')
					if code:
						message = f'{message}，错误码 {str(code)[:80]}'
					if code == 'AUTH_SESSION_LIMIT':
						message = '活动登录会话已达站点上限，请在仍登录的设备上撤销其他会话'
				response_headers = login_response.headers
				for header_name in ('x-tengine-error', 'server'):
					if header_value := response_headers.get(header_name):
						message = f'{message}，{header_name}={header_value[:80]}'
				if not message:
					message = login_response.headers.get('content-type', '响应未包含 JSON 错误信息')
				raise AssertionError(f'登录接口返回 HTTP {login_response.status}，{message[:160]}')
			if not isinstance(login_result, dict) or not login_result.get('success'):
				message = (
					login_result.get('message', '登录接口未返回成功状态') if isinstance(login_result, dict) else ''
				)
				raise AssertionError(f'登录接口未成功：{str(message)[:160]}')
			login_data = login_result.get('data')
			if not isinstance(login_data, dict):
				raise AssertionError('登录接口没有返回登录凭证')
			if login_data.get('require_verification'):
				raise AssertionError('账号要求二次验证，当前账号配置无法完成验证码验证')
			session = login_data.get('session')
			session_id = session.get('sid') if isinstance(session, dict) else None
			if not isinstance(session_id, str):
				session_id = None

			try:
				stage = '打开个人资料页'
				page.goto(PROFILE_URL, wait_until='domcontentloaded')
				main = page.get_by_role('main')
				stage = '查找每日签到区域'
				expect(main.get_by_role('heading', name=CHECK_IN_HEADING_NAME)).to_be_visible(timeout=30000)
				checked_in = main.get_by_role('button', name=CHECKED_IN_BUTTON_NAME)
				check_in_now = main.get_by_role('button', name=CHECK_IN_NOW_BUTTON_NAME)
				expect(checked_in.or_(check_in_now).first).to_be_visible(timeout=30000)
				if checked_in.is_visible():
					expect(checked_in).to_be_disabled()
					return '今日已签到。'

				stage = '提交签到'
				check_in_now.click()
				expect(checked_in).to_be_disabled(timeout=30000)
				return '今日签到成功。'
			finally:
				try:
					logout_session(page, session_id)
				except Error:
					stage = '注销本次登录会话'
					raise
	except (AssertionError, Error) as error:
		page_path = urlsplit(page.url).path if page else '(页面未创建)'
		message = str(error).splitlines()
		detail = message[0].strip()[:160] if message else type(error).__name__
		raise AssertionError(f'{stage}，页面路径 {page_path}，{detail}') from error


def logout_session(page: Page, session_id: str | None) -> None:
	result = page.evaluate(
		"""async (sessionId) => {
			const headers = sessionId ? { 'X-Auth-Session': sessionId } : {}
			const response = await fetch('/api/user/auth/logout', {
				method: 'POST',
				credentials: 'same-origin',
				headers,
			})
			return { ok: response.ok, status: response.status }
		}""",
		session_id,
	)
	if not isinstance(result, dict):
		raise Error('注销登录会话返回格式无效')
	if not result.get('ok'):
		status = result.get('status', '未知')
		raise Error(f'注销登录会话失败，HTTP {status}')


def report(summary: str) -> None:
	print(summary)
	if output_path := os.getenv('GITHUB_OUTPUT'):
		with open(output_path, 'a', encoding='utf-8') as output:
			print(f'summary={summary}', file=output)


def main() -> int:
	accounts = load_accounts_config()
	if not accounts or any(account.provider != 'anyrouter' for account in accounts):
		report('签到未执行，请检查 AnyRouter 账号配置。')
		return 1

	results = []
	failed = False
	with sync_playwright() as playwright:
		with playwright.chromium.launch() as browser:
			for index, account in enumerate(accounts, start=1):
				try:
					status = check_in(browser, account)
				except (AssertionError, Error) as error:
					details = str(error).splitlines()
					detail = details[0].strip()[:200] if details else ''
					failure = type(error).__name__
					if detail:
						failure = f'{failure}: {detail}'
					status = f'签到失败（{failure}）'
					failed = True
				results.append(f'账号 {index} {status}')
	report(' '.join(results))
	return int(failed)


if __name__ == '__main__':
	raise SystemExit(main())
