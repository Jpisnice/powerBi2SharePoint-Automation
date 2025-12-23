# Power BI to SharePoint Automated Export

Production-oriented Python automation that exports data from **Power BI Paginated Reports** to CSV and uploads them into a **SharePoint** document library on a schedule.

---

## 🎯 What This Does

```text
Power BI Paginated Report → Download as CSV → Upload to SharePoint
      (filterable)              (automated)         (timestamped)
```

- ✅ Exports large datasets from Power BI Paginated Reports
- ✅ Uploads to SharePoint with an automatic timestamp in the file name
- ✅ Uses a Service Principal (no interactive login)
- ✅ Suitable for Task Scheduler / cron / serverless hosting

---

## 📋 Prerequisites

- **Power BI**: A **Paginated Report** in a workspace where service principals are allowed.
- **SharePoint Online**: A document library where the CSV will be stored.
- **Azure / Entra ID**: An **App Registration (Service Principal)**.
- **Python**: 3.8+ on the machine that will run the script.

---

## 🚀 Quick Start (5–10 minutes)

### 1. Create Azure App Registration (Service Principal) and Secrets

In the Azure Portal:

1. Go to **Microsoft Entra ID → App registrations → New registration**.  
2. Name it (e.g. `PowerBI-SharePoint-Automation`), choose **Accounts in this organizational directory only**, click **Register**.  
3. From the **Overview** blade copy:
   - **Directory (tenant) ID** → `tenant_id`
   - **Application (client) ID** → `client_id`
4. Go to **Certificates & secrets → New client secret**:
   - Add a description and expiry, click **Add**
   - Copy the **Value** immediately → `client_secret` (you will not see it again)

Then assign API permissions (still in the same app):

1. Go to **API permissions → Add a permission**.  
2. Add **Power BI Service** → **Application permissions**, such as:
   - `Report.Read.All`
   - `Dataset.Read.All`  
3. Add **Microsoft Graph** → **Application permissions**:
   - `Sites.ReadWrite.All`
   - `Files.ReadWrite.All`
4. Click **Grant admin consent** for your tenant.

Finally, in **Power BI Admin Portal → Tenant settings**:

- Enable **Service principals can use Power BI APIs**, and
- Allow your app (or a security group that contains it) for the relevant settings.

These three values are the **secrets** the script needs:

- **`tenant_id`** – Directory (tenant) ID from the app registration
- **`client_id`** – Application (client) ID
- **`client_secret`** – Client secret value you created

> 🔐 Store these safely (Key Vault, environment variables, or local `config.json` that is in `.gitignore`).

### 2. Get Required Power BI and SharePoint IDs

#### Power BI workspace and report IDs

1. Open your **Paginated Report** in the Power BI Service.  
2. Look at the browser URL; it typically looks like:

   ```text
   https://app.powerbi.com/groups/{WORKSPACE_ID}/rdlreports/{REPORT_ID}/...
   ```

   - Copy `{WORKSPACE_ID}` → use as `workspace_id`
   - Copy `{REPORT_ID}` → use as `report_id`

#### SharePoint site URL and library name

1. In the browser, open the SharePoint **document library** where you want files saved.  
2. The site URL in the browser looks like:

   ```text
   https://yourtenant.sharepoint.com/sites/mysite/...
   ```

   For `config.json` use everything after `https://`, e.g.  
   `yourtenant.sharepoint.com/sites/mysite` → `site_url`.

3. The library name is shown in the UI (e.g. **Documents**, **Reports**). Use that string as `library_name`.  
4. Ensure your service principal has access to that site/library (SharePoint site permissions / Graph/PowerShell, depending on your org’s policies).

### 3. Configure `config.json`

Create or edit `config.json` in the project root:

```json
{
  "azure": {
    "tenant_id": "YOUR_TENANT_ID",
    "client_id": "YOUR_CLIENT_ID",
    "client_secret": "YOUR_CLIENT_SECRET"
  },
  "powerbi": {
    "workspace_id": "YOUR_WORKSPACE_ID",
    "report_id": "YOUR_REPORT_ID",
    "parameters": {}
  },
  "sharepoint": {
    "site_url": "yourtenant.sharepoint.com/sites/mysite",
    "library_name": "Documents",
    "file_name": "PowerBI_Export_{timestamp}.csv"
  }
}
```

- **`parameters`** is optional and can be used to pass paginated report parameters (examples below).
- The `{timestamp}` placeholder in `file_name` will be replaced with `YYYYMMDD_HHMMSS`.

> 💡 **Do not commit `config.json`** to source control; add it to `.gitignore`.

### 4. Install Dependencies and Run Locally

From the project root (where `main.py` is):

```bash
# 1) (Optional) Create and activate a virtualenv
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS/Linux

# 2) Install dependencies
pip install -r requirements.txt

# 3) Run once
python main.py

# 4) Check logs
type powerbi_automation.log     # Windows
# tail -50 powerbi_automation.log  # macOS/Linux
```

If everything is configured correctly you’ll see:

- Log entries for authentication, export, download, and upload.
- A new CSV in your SharePoint library, with the name defined in `file_name`.

### 5. Basic Deployment / Scheduling

The simplest deployment is to **keep this script on a machine that’s always on** and schedule `python main.py`.

#### Windows Task Scheduler

1. Open **Task Scheduler → Create Basic Task**.  
2. Choose a name and description.  
3. **Trigger**: pick **Daily / Weekly / Monthly** and a time (e.g. Monday at 02:00).  
4. **Action**: **Start a program**:
   - **Program/script**: full path to `python.exe` (preferably the one in `.venv\Scripts\python.exe`)
   - **Add arguments**: `"C:\path\to\powerBi2SharePoint Automation\main.py"`
   - **Start in**: `"C:\path\to\powerBi2SharePoint Automation"`
5. Finish, then open **Properties → General** and (optionally) select:
   - “Run whether user is logged on or not”
   - “Run with highest privileges”

#### Linux / macOS (cron)

Edit your crontab:

```bash
crontab -e

# Example: run every Monday at 02:00
0 2 * * 1 /usr/bin/python "/path/to/powerBi2SharePoint Automation/main.py" >> "/path/to/powerBi2SharePoint Automation/powerbi_automation.log" 2>&1
```

You can adjust the cadence (daily, monthly, etc.) as needed.

#### Azure Functions (optional, advanced)

For a fully serverless setup:

- Wrap the orchestration call in a timer-triggered Azure Function.  
- Store `tenant_id`, `client_id`, `client_secret`, and a JSON config in **Application settings** / Key Vault.  
- In the function code, load that config and call `AutomationOrchestrator.run()`.  
- Use the Azure Portal “Monitor” blade to see invocations and logs.

---

## 📁 File Structure

```text
powerBi2SharePoint Automation/
├── main.py                # Thin entry point (run this)
├── orchestrator.py        # Orchestrates export + upload
├── auth.py                # Azure AD / Entra ID authentication
├── powerbi_exporter.py    # Power BI Paginated Report export logic
├── sharepoint_uploader.py # SharePoint upload via Microsoft Graph
├── config.json            # Your configuration (NOT committed)
├── requirements.txt       # Python dependencies
└── README.md              # This file
```

---

## 🔧 Configuration Details

### Power BI Parameters (optional)

Many paginated reports accept parameters. You can pass them via `config.json`:

```json
{
  "powerbi": {
    "parameters": {
      "DateRange": "Last30Days",
      "Region": "North America",
      "Department": "Sales"
    }
  }
}
```

The exact parameter names/values must match your report definition.

### Multiple Reports

You can run multiple configurations by using different config files and the `CONFIG_FILE` environment variable:

```bash
# Windows
set CONFIG_FILE=config_report1.json & python main.py
set CONFIG_FILE=config_report2.json & python main.py

# Linux/macOS
CONFIG_FILE=config_report1.json python main.py
CONFIG_FILE=config_report2.json python main.py
```

Each config can point to a different workspace/report/sharepoint destination.

---

## 🏗️ Architecture Overview

```text
┌─────────────────────────────────────────────────────────────┐
│                 AutomationOrchestrator                      │
├─────────────────────────────────────────────────────────────┤
│  - Loads config.json                                       │
│  - Coordinates export + upload                             │
│                                                            │
│  ┌──────────────────┐  ┌──────────────────┐  ┌───────────┐ │
│  │ AzureAuthenticator│  │ PowerBIExporter  │  │ SharePoint│ │
│  │ (auth.py)         │  │ (powerbi_...)    │  │ Uploader  │ │
│  │ - Tokens (OAuth2) │  │ - Start export   │  │ (share...)│ │
│  │                   │  │ - Poll status    │  │ - Upload  │ │
│  └──────────────────┘  └──────────────────┘  └───────────┘ │
└─────────────────────────────────────────────────────────────┘
    ↓                 ↓                    ↓
  Entra ID         Power BI REST        Microsoft Graph
  (Azure AD)        API (reports)        API (SharePoint)
```

High-level workflow:

1. **Authenticate** using the service principal.  
2. **Start export** of the paginated report to CSV.  
3. **Poll** export status until it succeeds or fails.  
4. **Download** the generated CSV to a temporary file.  
5. **Upload** the CSV into SharePoint using a chunked upload session.  
6. **Clean up** the temporary file.

---

## 🔐 Security Best Practices

- **Never commit secrets**:

  ```bash
  echo "config.json" >> .gitignore
  ```

- Prefer **environment variables** or a secret store for `client_secret` in production.  
- Restrict permissions:
  - In Power BI, only allow the service principal to the required workspaces.  
  - In SharePoint, give it write access only to the necessary sites/libraries.  
- **Rotate client secrets** regularly (e.g. every 6–12 months).  
- Monitor Azure / Power BI / SharePoint audit logs for unusual activity.

---

## 🐛 Troubleshooting (Common Issues)

**"Token acquisition failed"**
- Check that `tenant_id`, `client_id`, and `client_secret` in `config.json` match the app registration.  
- Ensure API permissions are granted and admin consent has been given.

**"Export failed"**
- Confirm the target is a **Paginated Report**, not a standard Power BI report.  
- Verify `workspace_id` and `report_id` are correct.  
- Ensure the service principal is allowed to access that workspace/report.

**"SharePoint upload failed"**
- Double-check `site_url` and `library_name`.  
- Visit the site/library in a browser to confirm it exists.  
- Confirm your service principal has write access to that library.

To inspect logs:

```bash
# View last 50 lines
tail -50 powerbi_automation.log

# Search for errors
grep ERROR powerbi_automation.log
```

---

## ✅ Production Checklist

Before considering this “production ready”, verify:

- [ ] Service principal (app registration) created with correct API permissions.  
- [ ] Power BI Paginated Report created and accessible to the service principal.  
- [ ] SharePoint library exists and service principal has write access.  
- [ ] `config.json` filled with correct IDs, URLs, and parameters.  
- [ ] Local test successful (`python main.py`).  
- [ ] A schedule is set up (Task Scheduler / cron / Azure Functions).  
- [ ] Logs are monitored regularly (at least after the first few runs).  

---

**You’re ready to automate your Power BI → SharePoint exports.**  
Start by wiring up the service principal and `config.json`, then run `python main.py` to confirm everything works. 🚀


#   p o w e r B i 2 S h a r e P o i n t - A u t o m a t i o n  
 #   p o w e r B i 2 S h a r e P o i n t - A u t o m a t i o n  
 #   p o w e r B i 2 S h a r e P o i n t - A u t o m a t i o n  
 #   p o w e r B i 2 S h a r e P o i n t - A u t o m a t i o n  
 