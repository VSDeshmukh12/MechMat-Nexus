import { Route, Routes } from "react-router-dom";
import { HealthProvider } from "./context/HealthContext";
import { CompareProvider } from "./context/CompareContext";
import { AppShell } from "./components/layout/AppShell";
import Dashboard from "./pages/Dashboard";
import Explorer from "./pages/Explorer";
import Predict from "./pages/Predict";
import Recommend from "./pages/Recommend";
import Compare from "./pages/Compare";
import About from "./pages/About";
import Explain from "./pages/Explain";
import { Empty } from "./components/ui";

export default function App() {
  return (
    <HealthProvider><CompareProvider>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<Dashboard />} />
          <Route path="explorer" element={<Explorer />} />
          <Route path="predict" element={<Predict />} />
          <Route path="recommend" element={<Recommend />} />
          <Route path="compare" element={<Compare />} />
          <Route path="explain" element={<Explain />} />
          <Route path="about" element={<About />} />
          <Route path="*" element={<Empty title="Page not found">Use the menu to open one of the seven pages.</Empty>} />
        </Route>
      </Routes>
    </CompareProvider></HealthProvider>
  );
}
