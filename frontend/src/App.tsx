import { useEffect } from "react";
import { Header } from "@/components/ui/header-2";
import { HomeHero } from "@/components/home-hero";
import { AssessmentForm } from "@/components/assessment-form";
import { ChatPanel } from "@/components/chat-panel";
import { ProfileSection } from "@/components/profile-section";
import { useAuth } from "@/contexts/AuthContext";

export default function App() {
  const { user, loading } = useAuth();

  // After sign-in redirect (backend sends to /#profile), scroll to profile when ready
  useEffect(() => {
    if (loading || !user || window.location.hash !== "#profile") return;
    const el = document.getElementById("profile");
    el?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [user, loading]);

  return (
    <div className="w-full min-h-screen overflow-y-auto bg-background">
      <Header />
      <main className="mx-auto w-full max-w-6xl">
        <HomeHero />
        <div className="mx-auto w-full max-w-4xl px-4 py-6 space-y-16">
          <ProfileSection />
          <section id="assessment" className="scroll-mt-20">
            <AssessmentForm />
          </section>
          <section id="ask" className="scroll-mt-20">
            <ChatPanel />
          </section>
          <section id="about" className="scroll-mt-20 py-8">
            <h2 className="text-2xl font-semibold text-foreground mb-4">About</h2>
            <p className="text-muted-foreground">
              Hypertension Detection helps you assess cardiovascular risk and get AI-powered
              suggestions for medication, diet, and lifestyle. Always consult a healthcare
              provider for diagnosis and prescriptions.
            </p>
          </section>
        </div>
      </main>
    </div>
  );
}
