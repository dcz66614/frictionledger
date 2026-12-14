# REVIEW_PACK_03.md — P050 FrictionLedger T011 review pack 3/22

## FILE: examples/batch-100.json LINES 1-1638 FILE_SHA256 395042c3d404ca9342f75eac5551cc1c2ce150380c2ca2469a3c1b4ff07ae84b FILE_BYTES 80653

```text
{
  "schema": "frictionledger.batch/v1",
  "seed": 20261129,
  "generator": "deterministic integer generator, random.Random(20261129), P050-T002",
  "trades": [
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-001",
      "currency": "USD",
      "side": "SHORT",
      "quantity": "93",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "53.83",
        "spread_bps": "54",
        "slippage_bps": "12"
      },
      "exit": {
        "mid_price": "53.18",
        "spread_bps": "2",
        "slippage_bps": "9"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-002",
      "currency": "USD",
      "side": "LONG",
      "quantity": "19",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "176.00",
        "spread_bps": "40",
        "slippage_bps": "2"
      },
      "exit": {
        "mid_price": "179.49",
        "spread_bps": "1",
        "slippage_bps": "15"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-003",
      "currency": "USD",
      "side": "SHORT",
      "quantity": "79",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "58.70",
        "spread_bps": "50",
        "slippage_bps": "20"
      },
      "exit": {
        "mid_price": "56.14",
        "spread_bps": "57",
        "slippage_bps": "13"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-004",
      "currency": "USD",
      "side": "LONG",
      "quantity": "63",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "50.76",
        "spread_bps": "38",
        "slippage_bps": "0"
      },
      "exit": {
        "mid_price": "52.06",
        "spread_bps": "28",
        "slippage_bps": "7"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-005",
      "currency": "USD",
      "side": "LONG",
      "quantity": "63",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "165.40",
        "spread_bps": "36",
        "slippage_bps": "16"
      },
      "exit": {
        "mid_price": "164.40",
        "spread_bps": "27",
        "slippage_bps": "0"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-006",
      "currency": "USD",
      "side": "SHORT",
      "quantity": "94",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "156.93",
        "spread_bps": "38",
        "slippage_bps": "18"
      },
      "exit": {
        "mid_price": "157.55",
        "spread_bps": "13",
        "slippage_bps": "1"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-007",
      "currency": "USD",
      "side": "SHORT",
      "quantity": "65",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "106.89",
        "spread_bps": "38",
        "slippage_bps": "1"
      },
      "exit": {
        "mid_price": "106.74",
        "spread_bps": "38",
        "slippage_bps": "0"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-008",
      "currency": "USD",
      "side": "SHORT",
      "quantity": "94",
      "multiplier": "1",
      "spread_convention": "PER_FILL_ADVERSE",
      "entry": {
        "mid_price": "182.21",
        "spread_bps": "36",
        "slippage_bps": "2"
      },
      "exit": {
        "mid_price": "178.83",
        "spread_bps": "42",
        "slippage_bps": "12"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-009",
      "currency": "USD",
      "side": "SHORT",
      "quantity": "93",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "95.70",
        "spread_bps": "43",
        "slippage_bps": "1"
      },
      "exit": {
        "mid_price": "93.57",
        "spread_bps": "56",
        "slippage_bps": "8"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-010",
      "currency": "USD",
      "side": "LONG",
      "quantity": "64",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "104.16",
        "spread_bps": "1",
        "slippage_bps": "14"
      },
      "exit": {
        "mid_price": "105.22",
        "spread_bps": "35",
        "slippage_bps": "10"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-011",
      "currency": "USD",
      "side": "LONG",
      "quantity": "54",
      "multiplier": "1",
      "spread_convention": "PER_FILL_ADVERSE",
      "entry": {
        "mid_price": "79.74",
        "spread_bps": "14",
        "slippage_bps": "9"
      },
      "exit": {
        "mid_price": "79.08",
        "spread_bps": "12",
        "slippage_bps": "3"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-012",
      "currency": "USD",
      "side": "SHORT",
      "quantity": "81",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "187.93",
        "spread_bps": "41",
        "slippage_bps": "5"
      },
      "exit": {
        "mid_price": "191.90",
        "spread_bps": "0",
        "slippage_bps": "11"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-013",
      "currency": "USD",
      "side": "LONG",
      "quantity": "74",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "86.76",
        "spread_bps": "44",
        "slippage_bps": "10"
      },
      "exit": {
        "mid_price": "90.11",
        "spread_bps": "29",
        "slippage_bps": "17"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-014",
      "currency": "USD",
      "side": "LONG",
      "quantity": "52",
      "multiplier": "1",
      "spread_convention": "PER_FILL_ADVERSE",
      "entry": {
        "mid_price": "148.62",
        "spread_bps": "1",
        "slippage_bps": "15"
      },
      "exit": {
        "mid_price": "147.01",
        "spread_bps": "23",
        "slippage_bps": "16"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-015",
      "currency": "USD",
      "side": "LONG",
      "quantity": "39",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "132.04",
        "spread_bps": "41",
        "slippage_bps": "19"
      },
      "exit": {
        "mid_price": "130.29",
        "spread_bps": "21",
        "slippage_bps": "13"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-016",
      "currency": "USD",
      "side": "LONG",
      "quantity": "55",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "161.53",
        "spread_bps": "17",
        "slippage_bps": "12"
      },
      "exit": {
        "mid_price": "165.09",
        "spread_bps": "43",
        "slippage_bps": "5"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-017",
      "currency": "USD",
      "side": "LONG",
      "quantity": "83",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "128.33",
        "spread_bps": "49",
        "slippage_bps": "1"
      },
      "exit": {
        "mid_price": "127.30",
        "spread_bps": "46",
        "slippage_bps": "8"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-018",
      "currency": "USD",
      "side": "SHORT",
      "quantity": "33",
      "multiplier": "1",
      "spread_convention": "PER_FILL_ADVERSE",
      "entry": {
        "mid_price": "113.84",
        "spread_bps": "37",
        "slippage_bps": "18"
      },
      "exit": {
        "mid_price": "118.32",
        "spread_bps": "50",
        "slippage_bps": "10"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-019",
      "currency": "USD",
      "side": "SHORT",
      "quantity": "39",
      "multiplier": "1",
      "spread_convention": "PER_FILL_ADVERSE",
      "entry": {
        "mid_price": "96.63",
        "spread_bps": "47",
        "slippage_bps": "8"
      },
      "exit": {
        "mid_price": "97.41",
        "spread_bps": "39",
        "slippage_bps": "14"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-020",
      "currency": "USD",
      "side": "SHORT",
      "quantity": "59",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "150.22",
        "spread_bps": "1",
        "slippage_bps": "4"
      },
      "exit": {
        "mid_price": "148.50",
        "spread_bps": "2",
        "slippage_bps": "4"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-021",
      "currency": "USD",
      "side": "LONG",
      "quantity": "45",
      "multiplier": "1",
      "spread_convention": "PER_FILL_ADVERSE",
      "entry": {
        "mid_price": "105.81",
        "spread_bps": "55",
        "slippage_bps": "13"
      },
      "exit": {
        "mid_price": "105.56",
        "spread_bps": "16",
        "slippage_bps": "4"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-022",
      "currency": "USD",
      "side": "SHORT",
      "quantity": "24",
      "multiplier": "1",
      "spread_convention": "PER_FILL_ADVERSE",
      "entry": {
        "mid_price": "120.80",
        "spread_bps": "28",
        "slippage_bps": "19"
      },
      "exit": {
        "mid_price": "122.14",
        "spread_bps": "51",
        "slippage_bps": "12"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-023",
      "currency": "USD",
      "side": "LONG",
      "quantity": "73",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "51.00",
        "spread_bps": "18",
        "slippage_bps": "14"
      },
      "exit": {
        "mid_price": "55.37",
        "spread_bps": "0",
        "slippage_bps": "7"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-024",
      "currency": "USD",
      "side": "SHORT",
      "quantity": "50",
      "multiplier": "1",
      "spread_convention": "PER_FILL_ADVERSE",
      "entry": {
        "mid_price": "50.46",
        "spread_bps": "36",
        "slippage_bps": "14"
      },
      "exit": {
        "mid_price": "50.41",
        "spread_bps": "8",
        "slippage_bps": "0"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-025",
      "currency": "USD",
      "side": "LONG",
      "quantity": "33",
      "multiplier": "1",
      "spread_convention": "PER_FILL_ADVERSE",
      "entry": {
        "mid_price": "147.99",
        "spread_bps": "29",
        "slippage_bps": "7"
      },
      "exit": {
        "mid_price": "148.73",
        "spread_bps": "48",
        "slippage_bps": "3"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-026",
      "currency": "USD",
      "side": "LONG",
      "quantity": "24",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "198.08",
        "spread_bps": "15",
        "slippage_bps": "17"
      },
      "exit": {
        "mid_price": "195.46",
        "spread_bps": "54",
        "slippage_bps": "12"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-027",
      "currency": "USD",
      "side": "SHORT",
      "quantity": "52",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "165.60",
        "spread_bps": "39",
        "slippage_bps": "7"
      },
      "exit": {
        "mid_price": "168.71",
        "spread_bps": "58",
        "slippage_bps": "12"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-028",
      "currency": "USD",
      "side": "LONG",
      "quantity": "61",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "158.54",
        "spread_bps": "35",
        "slippage_bps": "17"
      },
      "exit": {
        "mid_price": "163.35",
        "spread_bps": "24",
        "slippage_bps": "8"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-029",
      "currency": "USD",
      "side": "SHORT",
      "quantity": "89",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "70.79",
        "spread_bps": "45",
        "slippage_bps": "18"
      },
      "exit": {
        "mid_price": "75.65",
        "spread_bps": "34",
        "slippage_bps": "1"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-030",
      "currency": "USD",
      "side": "LONG",
      "quantity": "81",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "51.48",
        "spread_bps": "17",
        "slippage_bps": "19"
      },
      "exit": {
        "mid_price": "47.36",
        "spread_bps": "35",
        "slippage_bps": "3"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-031",
      "currency": "USD",
      "side": "LONG",
      "quantity": "43",
      "multiplier": "1",
      "spread_convention": "PER_FILL_ADVERSE",
      "entry": {
        "mid_price": "135.50",
        "spread_bps": "9",
        "slippage_bps": "10"
      },
      "exit": {
        "mid_price": "134.43",
        "spread_bps": "50",
        "slippage_bps": "10"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-032",
      "currency": "USD",
      "side": "LONG",
      "quantity": "77",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "179.87",
        "spread_bps": "55",
        "slippage_bps": "13"
      },
      "exit": {
        "mid_price": "182.12",
        "spread_bps": "31",
        "slippage_bps": "10"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-033",
      "currency": "USD",
      "side": "SHORT",
      "quantity": "97",
      "multiplier": "1",
      "spread_convention": "PER_FILL_ADVERSE",
      "entry": {
        "mid_price": "164.76",
        "spread_bps": "49",
        "slippage_bps": "6"
      },
      "exit": {
        "mid_price": "169.49",
        "spread_bps": "58",
        "slippage_bps": "20"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-034",
      "currency": "USD",
      "side": "LONG",
      "quantity": "61",
      "multiplier": "1",
      "spread_convention": "PER_FILL_ADVERSE",
      "entry": {
        "mid_price": "108.57",
        "spread_bps": "59",
        "slippage_bps": "0"
      },
      "exit": {
        "mid_price": "109.66",
        "spread_bps": "13",
        "slippage_bps": "7"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-035",
      "currency": "USD",
      "side": "LONG",
      "quantity": "85",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "127.23",
        "spread_bps": "56",
        "slippage_bps": "7"
      },
      "exit": {
        "mid_price": "123.63",
        "spread_bps": "4",
        "slippage_bps": "13"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-036",
      "currency": "USD",
      "side": "LONG",
      "quantity": "58",
      "multiplier": "1",
      "spread_convention": "PER_FILL_ADVERSE",
      "entry": {
        "mid_price": "165.08",
        "spread_bps": "6",
        "slippage_bps": "11"
      },
      "exit": {
        "mid_price": "162.56",
        "spread_bps": "7",
        "slippage_bps": "5"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-037",
      "currency": "USD",
      "side": "SHORT",
      "quantity": "50",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "163.66",
        "spread_bps": "39",
        "slippage_bps": "14"
      },
      "exit": {
        "mid_price": "158.77",
        "spread_bps": "38",
        "slippage_bps": "7"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-038",
      "currency": "USD",
      "side": "LONG",
      "quantity": "12",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "95.06",
        "spread_bps": "41",
        "slippage_bps": "7"
      },
      "exit": {
        "mid_price": "94.57",
        "spread_bps": "52",
        "slippage_bps": "1"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-039",
      "currency": "USD",
      "side": "SHORT",
      "quantity": "100",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "182.25",
        "spread_bps": "19",
        "slippage_bps": "17"
      },
      "exit": {
        "mid_price": "186.83",
        "spread_bps": "13",
        "slippage_bps": "18"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-040",
      "currency": "USD",
      "side": "SHORT",
      "quantity": "89",
      "multiplier": "1",
      "spread_convention": "PER_FILL_ADVERSE",
      "entry": {
        "mid_price": "152.08",
        "spread_bps": "34",
        "slippage_bps": "3"
      },
      "exit": {
        "mid_price": "150.87",
        "spread_bps": "54",
        "slippage_bps": "18"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-041",
      "currency": "USD",
      "side": "SHORT",
      "quantity": "86",
      "multiplier": "1",
      "spread_convention": "PER_FILL_ADVERSE",
      "entry": {
        "mid_price": "181.25",
        "spread_bps": "18",
        "slippage_bps": "14"
      },
      "exit": {
        "mid_price": "176.69",
        "spread_bps": "14",
        "slippage_bps": "10"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-042",
      "currency": "USD",
      "side": "SHORT",
      "quantity": "49",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "92.35",
        "spread_bps": "25",
        "slippage_bps": "11"
      },
      "exit": {
        "mid_price": "91.28",
        "spread_bps": "20",
        "slippage_bps": "1"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-043",
      "currency": "USD",
      "side": "LONG",
      "quantity": "82",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "120.18",
        "spread_bps": "48",
        "slippage_bps": "20"
      },
      "exit": {
        "mid_price": "121.33",
        "spread_bps": "41",
        "slippage_bps": "12"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-044",
      "currency": "USD",
      "side": "LONG",
      "quantity": "24",
      "multiplier": "1",
      "spread_convention": "PER_FILL_ADVERSE",
      "entry": {
        "mid_price": "173.61",
        "spread_bps": "42",
        "slippage_bps": "17"
      },
      "exit": {
        "mid_price": "173.62",
        "spread_bps": "32",
        "slippage_bps": "8"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-045",
      "currency": "USD",
      "side": "SHORT",
      "quantity": "61",
      "multiplier": "1",
      "spread_convention": "PER_FILL_ADVERSE",
      "entry": {
        "mid_price": "89.66",
        "spread_bps": "58",
        "slippage_bps": "5"
      },
      "exit": {
        "mid_price": "88.39",
        "spread_bps": "47",
        "slippage_bps": "4"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-046",
      "currency": "USD",
      "side": "SHORT",
      "quantity": "24",
      "multiplier": "1",
      "spread_convention": "PER_FILL_ADVERSE",
      "entry": {
        "mid_price": "170.20",
        "spread_bps": "48",
        "slippage_bps": "11"
      },
      "exit": {
        "mid_price": "174.41",
        "spread_bps": "9",
        "slippage_bps": "20"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-047",
      "currency": "USD",
      "side": "SHORT",
      "quantity": "4",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "135.42",
        "spread_bps": "60",
        "slippage_bps": "4"
      },
      "exit": {
        "mid_price": "135.00",
        "spread_bps": "6",
        "slippage_bps": "6"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-048",
      "currency": "USD",
      "side": "SHORT",
      "quantity": "72",
      "multiplier": "1",
      "spread_convention": "PER_FILL_ADVERSE",
      "entry": {
        "mid_price": "176.35",
        "spread_bps": "1",
        "slippage_bps": "5"
      },
      "exit": {
        "mid_price": "180.51",
        "spread_bps": "13",
        "slippage_bps": "11"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-049",
      "currency": "USD",
      "side": "SHORT",
      "quantity": "24",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "120.87",
        "spread_bps": "26",
        "slippage_bps": "14"
      },
      "exit": {
        "mid_price": "117.65",
        "spread_bps": "48",
        "slippage_bps": "4"
      },
      "commission_entry": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "commission_exit": {
        "fixed_per_order": "0",
        "per_unit": "0",
        "notional_rate": "0.0005",
        "minimum": "0"
      },
      "tick_size": "0",
      "currency_decimals": 2
    },
    {
      "schema": "frictionledger.trade/v1",
      "trade_id": "B-050",
      "currency": "USD",
      "side": "SHORT",
      "quantity": "79",
      "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {
        "mid_price": "160.74",
        "spread_bps": "24",
        "slippage_bps": "6"
      },
      "exit": {
        "mid_price": "160.48",
        "spread_bps": "39",
```
