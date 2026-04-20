# Credit Control for ERPNext & POS Awesome

Production-grade receivable-ageing-based credit governance layer for ERPNext. Blocks or warns when customers with overdue invoices attempt further credit transactions. Works alongside — never replaces — ERPNext's native Credit Limit, Payment Terms, and Due Date logic.

## Architecture

```
credit_control/                    ← Git repo root
├── credit_control/                ← Python package (hooks.py lives here)
│   ├── hooks.py                   ← Doc events, scheduler, fixtures
│   ├── install.py                 ← Custom fields + seed data
│   ├── modules.txt                ← "Credit Control"
│   ├── api/
│   │   └── credit_check.py       ← 5 whitelisted API endpoints
│   ├── utils/
│   │   ├── policy.py              ← Policy resolution engine
│   │   ├── validation.py          ← Transaction validation hooks
│   │   ├── scheduler.py           ← Override expiry jobs
│   │   └── boot.py                ← Session boot info
│   ├── credit_control/            ← Module folder (doctypes + reports)
│   │   ├── doctype/
│   │   │   ├── credit_control_settings/
│   │   │   ├── credit_control_customer_group_rule/
│   │   │   ├── credit_control_territory_rule/
│   │   │   ├── credit_control_pos_profile_rule/
│   │   │   ├── credit_control_company_rule/
│   │   │   ├── credit_control_branch_rule/
│   │   │   ├── credit_control_log/
│   │   │   └── credit_control_override_request/
│   │   └── report/
│   │       ├── credit_violations_report/
│   │       ├── customers_currently_blocked/
│   │       └── override_audit_report/
│   ├── public/
│   │   ├── css/credit_control.css
│   │   └── js/credit_control.js
│   ├── tests/
│   │   └── test_credit_control.py
│   └── config/desktop.py
├── setup.py
├── pyproject.toml
└── README.md
```

## Installation

```bash
cd ~/frappe-bench
bench get-app https://github.com/your-org/credit_control.git
bench --site your-site.local install-app credit_control
bench --site your-site.local migrate
bench build --app credit_control
bench restart
```

## Setup

1. Go to **Credit Control Settings** → Enable → Set default ageing days (e.g. 60)
2. Configure enforcement scope (Sales Invoice, Sales Order, Delivery Note, POS)
3. Set override roles (e.g. `Credit Controller, Accounts Manager`)
4. Add rules per Customer Group / Territory / POS Profile / Company / Branch

## Validation Flow

```
Transaction validate event fires →
  App disabled? → PASS
  DocType not enforced? → PASS
  No customer / zero outstanding? → PASS
  Customer exempt? → PASS (logged)
  Temporary override active? → PASS (logged)
  Resolve policy (Customer > POS Profile > Branch > Group > Territory > Company > Global) →
  Get overdue info →
  No overdue or within limit? → PASS
  VIOLATION → Hard Block (throw) or Warning (msgprint)
  User has override role + provided reason? → OVERRIDDEN (logged)
```

## Reports

| Report | Description |
|--------|-------------|
| Credit Violations Report | All blocked/warned/overridden transactions |
| Customers Currently Blocked | Real-time view of blocked customers |
| Override Audit Report | All override actions with full context |

## Permission Matrix

| Role | Settings | Override | Logs | Reports |
|------|----------|---------|------|---------|
| System Manager | Full | Full | Full | Full |
| Accounts Manager | Read/Write | Approve | Read | Full |
| Credit Controller | Read | Approve | Read | Full |
| Sales User | — | — | — | — |

## Tests

```bash
bench run-tests --app credit_control
```

## License

MIT
