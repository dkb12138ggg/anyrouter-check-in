#!/usr/bin/env python3
"""Sign in and check in through the AnyRouter website."""

import re

from playwright.sync_api import Browser, Error, expect, sync_playwright

from utils.config import AccountConfig, load_accounts_config

ORIGIN = 'https://anyrouter.top'
SIGN_IN_URL = f'{ORIGIN}/sign-in'
PROFILE_URL = f'{ORIGIN}/profile'


def check_in(browser: Browser, account: AccountConfig) -> None:
	with browser.new_context(locale='zh-CN') as context:
		page = context.new_page()
		page.goto(SIGN_IN_URL, wait_until='domcontentloaded')
		expect(page).to_have_url(SIGN_IN_URL, timeout=30000)
		page.get_by_role('textbox', name='用户名或电子邮件', exact=True).fill(account.username)
		page.get_by_label('密码', exact=True).fill(account.password)
		page.get_by_role('button', name='登录', exact=True).click()
		expect(page).to_have_url(re.compile(r'^https://anyrouter\.top/dashboard(?:/|$)'), timeout=30000)

		page.goto(PROFILE_URL, wait_until='domcontentloaded')
		main = page.get_by_role('main')
		expect(main.get_by_role('heading', name='每日签到', exact=True)).to_be_visible(timeout=30000)
		checked_in = main.get_by_role('button', name='已签到', exact=True)
		check_in_now = main.get_by_role('button', name='立即签到', exact=True)
		expect(checked_in.or_(check_in_now).first).to_be_visible(timeout=30000)
		if checked_in.is_visible():
			expect(checked_in).to_be_disabled()
			print('今日已签到。')
			return

		check_in_now.click()
		expect(checked_in).to_be_disabled(timeout=30000)
		print('今日签到成功。')


def main() -> int:
	accounts = load_accounts_config()
	if not accounts or any(account.provider != 'anyrouter' for account in accounts):
		print('请在 ANYROUTER_ACCOUNTS 中配置 AnyRouter 账号。')
		return 1

	failed = False
	with sync_playwright() as playwright:
		with playwright.chromium.launch() as browser:
			for index, account in enumerate(accounts, start=1):
				print(f'账号 {index}')
				try:
					check_in(browser, account)
				except (AssertionError, Error):
					print('未能通过官网确认签到状态。请检查登录验证和个人资料页。')
					failed = True
	return int(failed)


if __name__ == '__main__':
	raise SystemExit(main())
