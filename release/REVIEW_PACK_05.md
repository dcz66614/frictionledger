# REVIEW_PACK_05.md — P050 FrictionLedger T011 review pack 5/22

## FILE: examples/batch-100.json LINES 3279-3307 FILE_SHA256 395042c3d404ca9342f75eac5551cc1c2ce150380c2ca2469a3c1b4ff07ae84b FILE_BYTES 80653

```text
      "multiplier": "1",
      "spread_convention": "PER_FILL_ADVERSE",
      "entry": {
        "mid_price": "93.26",
        "spread_bps": "52",
        "slippage_bps": "7"
      },
      "exit": {
        "mid_price": "92.55",
        "spread_bps": "59",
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
    }
  ]
}
```

## FILE: examples/schema/batch.schema.json LINES 1-229 FILE_SHA256 b4f1e3f0b12a80e05cc11f674c385fbadde46202fdb11cbb973e147621d5d3ef FILE_BYTES 11944

```text
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "frictionledger.batch/v1",
  "title": "FrictionLedger batch input v1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema",
    "trades"
  ],
  "properties": {
    "schema": {
      "const": "frictionledger.batch/v1"
    },
    "seed": {
      "type": "integer"
    },
    "generator": {
      "type": "string"
    },
    "trades": {
      "type": "array",
      "minItems": 1,
      "maxItems": 10000,
      "items": {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "frictionledger.trade/v1",
        "title": "FrictionLedger trade input v1",
        "type": "object",
        "additionalProperties": false,
        "required": [
          "schema",
          "trade_id",
          "currency",
          "side",
          "quantity",
          "multiplier",
          "spread_convention",
          "entry",
          "exit",
          "commission_entry",
          "commission_exit"
        ],
        "properties": {
          "schema": {
            "const": "frictionledger.trade/v1"
          },
          "trade_id": {
            "type": "string",
            "minLength": 1
          },
          "currency": {
            "type": "string",
            "minLength": 1
          },
          "side": {
            "enum": [
              "LONG",
              "SHORT"
            ]
          },
          "quantity": {
            "type": "string",
            "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
            "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
          },
          "multiplier": {
            "type": "string",
            "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
            "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
          },
          "spread_convention": {
            "enum": [
              "QUOTE_WIDTH",
              "PER_FILL_ADVERSE"
            ]
          },
          "entry": {
            "type": "object",
            "additionalProperties": false,
            "required": [
              "mid_price",
              "spread_bps",
              "slippage_bps"
            ],
            "properties": {
              "mid_price": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "spread_bps": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "slippage_bps": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              }
            }
          },
          "exit": {
            "type": "object",
            "additionalProperties": false,
            "required": [
              "mid_price",
              "spread_bps",
              "slippage_bps"
            ],
            "properties": {
              "mid_price": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "spread_bps": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "slippage_bps": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              }
            }
          },
          "commission_entry": {
            "type": "object",
            "additionalProperties": false,
            "required": [
              "fixed_per_order",
              "per_unit",
              "notional_rate",
              "minimum"
            ],
            "properties": {
              "fixed_per_order": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "per_unit": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "notional_rate": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "minimum": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              }
            }
          },
          "commission_exit": {
            "type": "object",
            "additionalProperties": false,
            "required": [
              "fixed_per_order",
              "per_unit",
              "notional_rate",
              "minimum"
            ],
            "properties": {
              "fixed_per_order": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "per_unit": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "notional_rate": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "minimum": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              }
            }
          },
          "tick_size": {
            "type": "string",
            "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
            "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
          },
          "currency_decimals": {
            "type": "integer",
            "minimum": 0,
            "maximum": 8
          },
          "stop": {
            "type": "object",
            "additionalProperties": false,
            "required": [
              "loss_pct",
              "anchor"
            ],
            "properties": {
              "loss_pct": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal string in [0, 0.5]; range enforced by validation.py (\u00a76.6). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "anchor": {
                "enum": [
                  "ENTRY_MID",
                  "ENTRY_FILL"
                ]
              }
            }
          }
        }
      }
    }
  }
}
```

## FILE: examples/schema/report.schema.json LINES 1-282 FILE_SHA256 c15f635eca43ab29ab2f238616478149a7db0ff3bf9f085103c3331885ee8465 FILE_BYTES 17285

```text
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "frictionledger.report/v1",
  "title": "FrictionLedger batch report v1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema",
    "trade_count",
    "totals",
    "rows",
    "validation_summary"
  ],
  "properties": {
    "schema": {
      "const": "frictionledger.report/v1"
    },
    "trade_count": {
      "type": "integer",
      "minimum": 0
    },
    "totals": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "gross_pnl",
        "total_friction",
        "net_pnl"
      ],
      "properties": {
        "gross_pnl": {
          "type": "string",
          "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
          "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
        },
        "total_friction": {
          "type": "string",
          "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
          "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
        },
        "net_pnl": {
          "type": "string",
          "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
          "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
        }
      }
    },
    "rows": {
      "type": "array",
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": [
          "trade_id",
          "spread_convention",
          "calculation_version",
          "gross_pnl",
          "total_friction",
          "net_pnl",
          "friction_bps",
          "entry_ledger",
          "exit_ledger"
        ],
        "properties": {
          "trade_id": {
            "type": "string"
          },
          "spread_convention": {
            "enum": [
              "QUOTE_WIDTH",
              "PER_FILL_ADVERSE"
            ]
          },
          "calculation_version": {
            "const": "frictionledger.calc/v1",
            "description": "Calculation version carried by every output row (\u00a77.2)."
          },
          "gross_pnl": {
            "type": "string",
            "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
            "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
          },
          "total_friction": {
            "type": "string",
            "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
            "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
          },
          "net_pnl": {
            "type": "string",
            "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
            "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
          },
          "friction_bps": {
            "type": "string",
            "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
            "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
          },
          "entry_ledger": {
            "type": "object",
            "additionalProperties": false,
            "required": [
              "order_side",
              "mid_price",
              "spread_per_fill_bps",
              "spread_cost",
              "slippage_cost",
              "rounding_cost",
              "fill_price",
              "commission"
            ],
            "properties": {
              "order_side": {
                "enum": [
                  "BUY",
                  "SELL"
                ]
              },
              "mid_price": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "spread_per_fill_bps": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "spread_cost": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "slippage_cost": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "rounding_cost": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "fill_price": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "commission": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              }
            }
          },
          "exit_ledger": {
            "type": "object",
            "additionalProperties": false,
            "required": [
              "order_side",
              "mid_price",
              "spread_per_fill_bps",
              "spread_cost",
              "slippage_cost",
              "rounding_cost",
              "fill_price",
              "commission"
            ],
            "properties": {
              "order_side": {
                "enum": [
                  "BUY",
                  "SELL"
                ]
              },
              "mid_price": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "spread_per_fill_bps": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "spread_cost": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "slippage_cost": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "rounding_cost": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "fill_price": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "commission": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              }
            }
          },
          "stop_ledger": {
            "type": "object",
            "additionalProperties": false,
            "required": [
              "anchor",
              "anchor_price",
              "stop_trigger_mid",
              "exit_fill_price",
              "exit_spread_cost",
              "exit_slippage_cost",
              "exit_rounding_cost",
              "exit_commission",
              "net_pnl_at_stop"
            ],
            "properties": {
              "anchor": {
                "enum": [
                  "ENTRY_MID",
                  "ENTRY_FILL"
                ]
              },
              "anchor_price": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "stop_trigger_mid": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "exit_fill_price": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "exit_spread_cost": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "exit_slippage_cost": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "exit_rounding_cost": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "exit_commission": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              },
              "net_pnl_at_stop": {
                "type": "string",
                "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
                "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
              }
            }
          }
        }
      }
    },
    "validation_summary": {
      "type": "string"
    }
  }
}
```
