# Frontend (React + TypeScript + Tailwind)

This folder contains the React app with the glassmorphism hero as the main page.

## Stack

- **Vite** – build tool
- **React 18** + **TypeScript**
- **Tailwind CSS** – styling
- **lucide-react** – icons
- **Components path:** `src/components/ui/` (shadcn-style; add more UI components here)

## Setup

1. **Install dependencies**
   ```bash
   cd frontend
   npm install
   ```

2. **Run dev server**
   ```bash
   npm run dev
   ```
   Open the URL shown (e.g. http://localhost:5173).

3. **Build for production**
   ```bash
   npm run build
   ```
   Output is in `frontend/dist/`. You can serve it with any static host or point Flask to it.

## Project structure

- `src/components/ui/` – UI components (e.g. `glassmorphism-trust-hero.tsx`)
- `src/App.tsx` – main page (renders the hero)
- `src/index.css` – Tailwind directives
- Path alias: `@/` → `src/` (use `import X from "@/components/ui/..."`)

## Adding shadcn/ui later

To add shadcn components (Button, Card, etc.):

1. From project root: `cd frontend`
2. Run: `npx shadcn@latest init`
3. Choose style (e.g. Default), base color (e.g. Zinc), and confirm `src/components.json`
4. Add components: `npx shadcn@latest add button`
5. Use `components/ui` as the default; the hero is already there.

## Background image

The hero uses an Unsplash image. To change it, edit the `backgroundImage` URL in `src/components/ui/glassmorphism-trust-hero.tsx`.
