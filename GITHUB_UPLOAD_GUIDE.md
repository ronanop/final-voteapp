# How to Upload to GitHub

## Step-by-Step Guide

### Step 1: Create a GitHub Repository

1. Go to [GitHub.com](https://github.com) and sign in
2. Click the **"+"** icon in the top right corner
3. Select **"New repository"**
4. Fill in the details:
   - **Repository name**: `blockchain-voting-app` (or any name you prefer)
   - **Description**: "Blockchain-based decentralized election voting system built with Flask"
   - **Visibility**: Choose **Public** (for portfolio) or **Private** (if you want to keep it private)
   - **DO NOT** initialize with README, .gitignore, or license (we already have these)
5. Click **"Create repository"**

### Step 2: Add Remote and Push

After creating the repository, GitHub will show you commands. Use these commands in your terminal:

```bash
# Add the remote repository (replace YOUR_USERNAME with your GitHub username)
git remote add origin https://github.com/YOUR_USERNAME/blockchain-voting-app.git

# Rename branch to main if needed (usually already main)
git branch -M main

# Push your code to GitHub
git push -u origin main
```

### Step 3: Verify Upload

1. Refresh your GitHub repository page
2. You should see all your files uploaded
3. The README.md will automatically display on the repository homepage

## Quick Commands (All at Once)

If you need to start fresh or commit everything:

```bash
# Check what will be committed
git status

# Add all files (respects .gitignore)
git add .

# Commit with a message
git commit -m "Initial commit: Blockchain voting application"

# Add remote (replace YOUR_USERNAME and REPO_NAME)
git remote add origin https://github.com/YOUR_USERNAME/REPO_NAME.git

# Push to GitHub
git push -u origin main
```

## Important Notes

✅ **What will be uploaded:**
- All source code files
- Templates
- README.md
- requirements.txt
- .gitignore
- Procfile

❌ **What will NOT be uploaded (thanks to .gitignore):**
- Database files (.db, .sqlite)
- Environment variables (.env)
- Python cache files (__pycache__)
- Virtual environments
- IDE settings

## Security Reminder

Before pushing to GitHub:
1. ✅ Make sure `.env` file is not in the repository (it's in .gitignore)
2. ✅ Database file won't be uploaded (it's in .gitignore)
3. ⚠️ Remove any hardcoded secrets from code (we already use environment variables)
4. ✅ Default admin credentials (admin/admin123) are only created in development mode

## Troubleshooting

### If you get "repository not found":
- Check the repository URL is correct
- Make sure you're using HTTPS (not SSH) if you haven't set up SSH keys

### If you get authentication errors:
- GitHub now requires Personal Access Token instead of password
- Go to: Settings → Developer settings → Personal access tokens → Generate new token
- Use the token as your password when prompted

### If you want to make changes later:
```bash
git add .
git commit -m "Your commit message"
git push
```

