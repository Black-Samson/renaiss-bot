import requests

def get_pokemon_card_price(card_name):
    """Fetch Pokemon card data from TCGdex"""
    try:
        search_url = f"https://api.tcgdex.net/v2/en/cards?name={card_name.lower()}"
        res = requests.get(search_url, timeout=8)
        data = res.json()

        if not data or not isinstance(data, list) or len(data) == 0:
            return None

        first = data[0]
        card_id = first.get("id")
        if not card_id:
            return None

        detail_url = f"https://api.tcgdex.net/v2/en/cards/{card_id}"
        detail_res = requests.get(detail_url, timeout=8)
        card = detail_res.json()

        return {
            "type": "card",
            "name": card.get("name", card_name),
            "set": card.get("set", {}).get("name", "Unknown"),
            "rarity": card.get("rarity", "Unknown"),
            "hp": card.get("hp", "N/A"),
            "types": ", ".join(card.get("types", [])) or "Unknown",
        }

    except Exception as e:
        print(f"TCGdex error: {e}")
        return None


def get_crypto_price(coin_name):
    """Fetch live crypto price from CoinGecko (free, no key needed)"""
    try:
        # Search for the coin ID first
        search_url = f"https://api.coingecko.com/api/v3/search?query={coin_name}"
        res = requests.get(search_url, timeout=8)
        search_data = res.json()

        coins = search_data.get("coins", [])
        if not coins:
            return None

        coin_id = coins[0]["id"]
        coin_symbol = coins[0]["symbol"].upper()
        coin_full_name = coins[0]["name"]

        # Fetch live price
        price_url = f"https://api.coingecko.com/api/v3/simple/price"
        params = {
            "ids": coin_id,
            "vs_currencies": "usd",
            "include_24hr_change": "true",
            "include_market_cap": "true",
        }
        price_res = requests.get(price_url, params=params, timeout=8)
        price_data = price_res.json()

        coin_info = price_data.get(coin_id, {})
        if not coin_info:
            return None

        price = coin_info.get("usd", 0)
        change = coin_info.get("usd_24h_change", 0)
        market_cap = coin_info.get("usd_market_cap", 0)

        change_emoji = "📈" if change and change > 0 else "📉"

        return {
            "type": "crypto",
            "name": coin_full_name,
            "symbol": coin_symbol,
            "price": f"${price:,.2f}",
            "change_24h": f"{change_emoji} {change:.2f}%" if change else "N/A",
            "market_cap": f"${market_cap:,.0f}" if market_cap else "N/A",
        }

    except Exception as e:
        print(f"CoinGecko error: {e}")
        return None


def smart_lookup(query):
    """Try card first, fall back to crypto"""
    card = get_pokemon_card_price(query)
    if card:
        return card
    crypto = get_crypto_price(query)
    if crypto:
        return crypto
    return None