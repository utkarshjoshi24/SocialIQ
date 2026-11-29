# Deploying SocialIQ (free)

Three free services, set up in this order:

| # | What | Where | Free plan |
|---|---|---|---|
| 1 | Database | MongoDB Atlas | M0 cluster |
| 2 | Backend + ML (one service) | Render | Free web service |
| 3 | Frontend | Vercel | Hobby |

The backend and the Python ML service run together in **one** Render service
(`Dockerfile` + `render.yaml` in this repo), so you only deploy two things.

---

## 1. MongoDB Atlas — database (about 5 min)

1. Sign up at <https://www.mongodb.com/cloud/atlas> → **Create** a cluster → choose **M0 (Free)**.
2. **Database Access** → **Add New Database User** → username + password (save them).
3. **Network Access** → **Add IP Address** → **Allow Access from Anywhere** (`0.0.0.0/0`).
   Render's free plan has no fixed IP, so this is required.
4. **Connect** → **Drivers** → copy the connection string. Put your password in it and add
   the database name `socialiq` before the `?`:

   ```text
   mongodb+srv://USER:PASSWORD@cluster0.xxxxx.mongodb.net/socialiq?retryWrites=true&w=majority
   ```

   Keep this string private — it is your database password.

## 2. Render — backend + ML (about 10 min, first build takes a few minutes)

1. Push the latest code to GitHub.
2. Sign up at <https://render.com> with GitHub.
3. **New** → **Blueprint** → select the `SocialIQ` repository → Render reads `render.yaml`.
4. It asks for two values:
   - `MONGODB_URI` → the Atlas string from step 1
   - `CLIENT_URL` → type `https://example.com` for now (you will fix it in step 4)
5. Click **Apply**. Wait until the service shows **Live**.
6. Copy the service URL, e.g. `https://socialiq-api.onrender.com`, and check
   `https://socialiq-api.onrender.com/api/health` shows `{"status":"ok"}`.

`JWT_SECRET` is generated automatically by Render — you never need to see it.

## 3. Vercel — frontend (about 5 min)

1. Sign up at <https://vercel.com> with GitHub → **Add New** → **Project** → import `SocialIQ`.
2. **Root Directory** → `frontend` (Vercel detects Vite automatically).
3. **Environment Variables** → add
   `VITE_API_URL` = your Render URL from step 2 (no `/api`, no trailing slash).
4. **Deploy**. Copy your site URL, e.g. `https://socialiq.vercel.app`.

## 4. Connect them

1. Render → your service → **Environment** → set `CLIENT_URL` to your Vercel URL
   (e.g. `https://socialiq.vercel.app`, no trailing slash) → **Save** (it redeploys).
2. Open your Vercel URL → **Get started** → create an account → upload a CSV.

Done. Every `git push` to `main` now redeploys both sites automatically.

---

## Keep it fast for a demo or viva

Render's free service **sleeps after ~15 minutes without traffic**; the next visit then
waits 30–60 s while it wakes. Prevent that with a free uptime monitor:

1. Sign up at <https://uptimerobot.com> (free plan).
2. **Add New Monitor** → type **HTTP(s)** → URL `https://<your-service>.onrender.com/api/health`
   → interval **5 minutes** → **Create Monitor**.

It pings the backend so it never sleeps. One always-on service fits within Render's free
monthly instance hours (750 h ≈ a 31-day month); pause the monitor after the viva if you
deploy other free Render services.

### Viva-day checklist

- [ ] **Day before:** sign in on the live site, check Dashboard, Analytics, Insights, Compare
      and Prediction all show data (upload `sample_data/socialiq_sample_posts.csv` if needed).
- [ ] **Day before:** make sure the URL you will open is public (Vercel → Settings →
      Deployment Protection → Vercel Authentication **off**, or use the domain in
      Settings → Domains) and is listed in Render's `CLIENT_URL`.
- [ ] **30 minutes before:** open the site and click through every page once (warms the backend).
- [ ] **Backup:** have the project running locally (`README.md` → Quick Start) in another
      browser tab — it needs no internet and responds instantly.
- [ ] **Backup 2:** record a 2–3 minute screen video of the full flow in case of network trouble.

## Good to know

- **Cold start:** Render's free service sleeps after ~15 minutes without traffic. The first
  request after that takes ~30–60 s. Open the site a minute before a demo or viva.
- **If you change `VITE_API_URL`**, redeploy on Vercel (it is baked in at build time).
- **CORS error in the browser console?** `CLIENT_URL` on Render must exactly match the
  Vercel address you are using (Vercel *preview* URLs are different from the main one).
- **Analytics/Insights/Compare not loading?** Check Render → **Logs**; these pages run Python
  inside the same service.
- **Sample data:** `analytics/data/synthetic_training_data.csv` can be uploaded on the
  Upload page (rows for `Twitter` are rejected; the app uses `Twitter/X`).
