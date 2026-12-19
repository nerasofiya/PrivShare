@'
import PrivShareWizard from "./components/PrivShareWizard";

export default function App() {
  return (
    <main style={{ padding: "16px" }}>
      <PrivShareWizard />
    </main>
  );
}
'@ | Set-Content -Path .\src\App.jsx -Encoding UTF8
