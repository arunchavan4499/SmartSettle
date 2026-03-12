import { BrowserRouter, Routes, Route } from "react-router-dom";
import Sidebar from "./components/Sidebar";
import SchedulePage from "./pages/SchedulePage";
import VerifyPage from "./pages/VerifyPage";
import ChannelsPage from "./pages/ChannelsPage";

export default function App() {
  return (
    <BrowserRouter>
      <div className="app-layout">
        <Sidebar />
        <main className="main-content">
          <Routes>
            <Route path="/" element={<SchedulePage />} />
            <Route path="/verify" element={<VerifyPage />} />
            <Route path="/channels" element={<ChannelsPage />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
}
