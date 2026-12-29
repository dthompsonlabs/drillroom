import "@fontsource-variable/ibm-plex-sans/wght.css";
import "@fontsource/atkinson-hyperlegible/400.css";
import "@fontsource/atkinson-hyperlegible/700.css";
import "@fontsource/ibm-plex-mono/400.css";
import "@fontsource/ibm-plex-mono/500.css";
import "./base.css";
import "./app.css";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Route, Routes } from "react-router";
import { Shell } from "./Shell";
import { DisplaySettings } from "./pages/DisplaySettings";
import { Past } from "./pages/Past";
import { ReviewPage } from "./pages/Review";
import { RoomPage } from "./pages/Room";
import { Scenarios } from "./pages/Scenarios";
import { Start } from "./pages/Start";
import { Missing } from "./ui";

const client = new QueryClient({ defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false, staleTime: 500 } } });
const root = document.getElementById("root");
if (!root) throw new Error("The page is missing its root element");

createRoot(root).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <BrowserRouter>
        <Routes>
          <Route element={<Shell />}>
            <Route index element={<Scenarios />} />
            <Route path="start/:id" element={<Start />} />
            <Route path="exercises/:id" element={<RoomPage />} />
            <Route path="exercises/:id/review" element={<ReviewPage />} />
            <Route path="past" element={<Past />} />
            <Route path="display" element={<DisplaySettings />} />
            <Route path="*" element={<Missing />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
