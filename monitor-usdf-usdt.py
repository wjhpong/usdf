import requests
import time

FEISHU_WEBHOOK = "https://open.feishu.cn/open-apis/bot/v2/hook/02e03e32-58ad-4352-9b35-4ced6920e1c6"
DEXSCREENER_API = "https://api.dexscreener.com/latest/dex/pairs/ethereum/0xc275a7390966e4bcbf331b837cd7316c4a3efa83"
REFRESH_INTERVAL = 30  # 秒
SEND_INTERVAL = 10800    # 3小时
REDEEM_FEE_RATE = 0.001  # 0.1%
REDEEM_DAYS = 2  # 48小时到账

USDF_SYMBOL = "USDF"
USDT_SYMBOL = "USDT"

# ParaSwap API配置
PARASWAP_API = "https://api.paraswap.io/swap"
PARASWAP_SRC_TOKEN = "0x55d398326f99059ff775485246999027b3197955"  # USDT
PARASWAP_DEST_TOKEN = "0x5a110fc00474038f6c02e89c707d638602ea44b5"  # USDF
PARASWAP_NETWORK = 56 

# KyberSwap API配置
KYBERSWAP_API = "https://aggregator-api.kyberswap.com/bsc/api/v1/routes"
KYBERSWAP_SRC_TOKEN = "0x55d398326f99059fF775485246999027B3197955"  # USDT
KYBERSWAP_DEST_TOKEN = "0x5A110fC00474038f6c02E89C707D638602EA44B5"  # USDF


def get_usdf_usdt_price_paraswap(amount_usdt=5000):
    try:
        params = {
            "srcToken": PARASWAP_SRC_TOKEN,
            "srcDecimals": 18,
            "destToken": PARASWAP_DEST_TOKEN,
            "destDecimals": 18,
            "amount": str(int(amount_usdt * 1e18)),  # USDT 18位精度
            "side": "SELL",
            "network": PARASWAP_NETWORK,
            "userAddress": "0x3173a9c99977e43f9df11d67badc745b288bdd75",
            "version": "6.2",
            "slippage": 100,  # 1%
            "maxImpact": 10,  # 10%
        }
        resp = requests.get(PARASWAP_API, params=params, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            price_route = data.get('priceRoute')
            if not price_route:
                print("未找到priceRoute数据")
                return None
            dest_amount = float(price_route.get('destAmount', 0)) / 1e18  # USDF 18位精度
            src_amount = float(price_route.get('srcAmount', 0)) / 1e18
            if src_amount == 0:
                return None
            price_usdt = src_amount / dest_amount if dest_amount > 0 else 0
            return {'price': price_usdt, 'platform': 'ParaSwap', 'dest_amount': dest_amount}
        else:
            print(f"Paraswap返回异常: {resp.status_code} {resp.text}")
    except Exception as e:
        print(f"获取Paraswap USDF/USDT价格异常: {e}")
    return None


def get_usdf_usdt_price_kyberswap(amount_usdt=5000):
    try:
        params = {
            "tokenIn": KYBERSWAP_SRC_TOKEN,
            "tokenOut": KYBERSWAP_DEST_TOKEN,
            "amountIn": str(int(amount_usdt * 1e18)),  # USDT 18位精度
            "gasInclude": "true"
        }
        resp = requests.get(KYBERSWAP_API, params=params, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            if data.get('code') != 0 or not data.get('data') or not data.get('data').get('routeSummary'):
                print("KyberSwap返回数据格式异常")
                return None
                
            route_summary = data['data']['routeSummary']
            dest_amount = float(route_summary.get('amountOut', 0)) / 1e18  # USDF 18位精度
            src_amount = float(route_summary.get('amountIn', 0)) / 1e18
            
            if src_amount == 0:
                return None
                
            price_usdt = src_amount / dest_amount if dest_amount > 0 else 0
            return {'price': price_usdt, 'platform': 'KyberSwap', 'dest_amount': dest_amount}
        else:
            print(f"KyberSwap返回异常: {resp.status_code} {resp.text}")
    except Exception as e:
        print(f"获取KyberSwap USDF/USDT价格异常: {e}")
    return None


def calculate_annual_yield(buy_price, amount_usdt, fee_rate=0.005, days=2):
    if buy_price <= 0:
        return 0, 0, 0
    usdf_amount = amount_usdt / buy_price
    redeem_usdt = usdf_amount * (1 - fee_rate)
    profit = redeem_usdt - amount_usdt
    period_yield = profit / amount_usdt
    annual_yield = ((1 + period_yield) ** (365 / days) - 1) * 100
    return usdf_amount, profit, annual_yield


def send_feishu_message_card(data):
    # 计算赎回USDT数量和收益（基于现有逻辑）
    usdf_amount = data.get('usdf_amount', 0)
    redeem_usdt = usdf_amount * (1 - data['redeem_fee_rate']) if usdf_amount > 0 else 0
    profit = redeem_usdt - data['amount_usdt'] if redeem_usdt > 0 else 0
    
    card = {
        "msg_type": "interactive",
        "card": {
            "config": {"wide_screen_mode": True},
            "header": {
                "title": {"tag": "plain_text", "content": "🔄 USDF套利监控"},
                "template": "blue"
            },
            "elements": [
                {"tag": "div", "text": {"tag": "lark_md", "content": f"时间: {data['time']}\n套利金额: {data['amount_usdt']} USDT\n到账周期: {data['redeem_days']}天"}},
                {"tag": "hr"},
                {"tag": "div", "fields": [
                    {"is_short": True, "text": {"tag": "lark_md", "content": f"USDF/USDT价格\n{data['price_usdt']:.6f}"}},
                    {"is_short": True, "text": {"tag": "lark_md", "content": f"买入USDF数量\n{usdf_amount:.4f} USDF"}},
                    {"is_short": True, "text": {"tag": "lark_md", "content": f"赎回USDT数量\n{redeem_usdt:.4f} USDT"}},
                    {"is_short": True, "text": {"tag": "lark_md", "content": f"赎回收益\n{profit:.4f} USDT"}},
                    {"is_short": True, "text": {"tag": "lark_md", "content": f"赎回手续费\n{data['redeem_fee_rate']*100:.2f}%"}},
                    {"is_short": True, "text": {"tag": "lark_md", "content": f"年化收益率\n{data['annual_yield']:.4f}%"}}
                ]}
            ]
        }
    }
    try:
        resp = requests.post(FEISHU_WEBHOOK, json=card, timeout=10)
        if resp.status_code == 200:
            print("飞书卡片消息发送成功")
        else:
            print(f"飞书卡片消息发送失败: {resp.text}")
    except Exception as e:
        print(f"发送飞书卡片消息时出错: {e}")


def monitor_loop():
    print("USDF套利监控启动...")
    last_send_time = 0
    amount_usdt = 10000  # 固定监控金额
    while True:
        try:
            now = time.time()
            send_feishu = (now - last_send_time) >= SEND_INTERVAL
            current_time = time.strftime('%Y-%m-%d %H:%M:%S')
            
            # 获取两个平台的价格
            paraswap_result = get_usdf_usdt_price_paraswap(amount_usdt)
            kyberswap_result = get_usdf_usdt_price_kyberswap(amount_usdt)
            
            # 比较两个平台的价格，选择最优价格
            best_result = None
            if paraswap_result and kyberswap_result:
                # 价格越低越好（买入USDT换USDF，价格低意味着能换到更多USDF）
                if paraswap_result['price'] <= kyberswap_result['price']:
                    best_result = paraswap_result
                else:
                    best_result = kyberswap_result
                print(f"[{current_time}] ParaSwap价格: {paraswap_result['price']:.6f}, KyberSwap价格: {kyberswap_result['price']:.6f}, 最优平台: {best_result['platform']}")
            elif paraswap_result:
                best_result = paraswap_result
                print(f"[{current_time}] 仅获取到ParaSwap价格: {paraswap_result['price']:.6f}")
            elif kyberswap_result:
                best_result = kyberswap_result
                print(f"[{current_time}] 仅获取到KyberSwap价格: {kyberswap_result['price']:.6f}")
            else:
                print(f"[{current_time}] 未能获取任何平台的价格")
            
            if best_result:
                price_usdt = best_result['price']
                usdf_amount, profit, annual_yield = calculate_annual_yield(price_usdt, amount_usdt, fee_rate=REDEEM_FEE_RATE, days=REDEEM_DAYS)
                print(f"[{current_time}] 最优平台: {best_result['platform']}, USDF/USDT: {price_usdt:.6f} 买入USDF: {usdf_amount:.4f} 赎回收益: {profit:.4f} USDT 年化收益率: {annual_yield:.4f}% 手续费: {REDEEM_FEE_RATE*100:.2f}%")
                
                if send_feishu:
                    card_data = {
                        'time': current_time,
                        'amount_usdt': amount_usdt,
                        'price_usdt': price_usdt,
                        'usdf_amount': usdf_amount,
                        'redeem_fee_rate': REDEEM_FEE_RATE,
                        'annual_yield': annual_yield,
                        'profit': profit,
                        'redeem_days': REDEEM_DAYS,
                        'platform': best_result['platform']
                    }
                    send_feishu_message_card(card_data)
                    last_send_time = now
            
            time.sleep(REFRESH_INTERVAL)
        except Exception as e:
            print(f"监控循环发生错误: {e}")
            time.sleep(REFRESH_INTERVAL)


if __name__ == "__main__":
    monitor_loop()
