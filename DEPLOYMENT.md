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
