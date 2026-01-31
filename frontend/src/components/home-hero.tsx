import HeroSection from "@/components/ui/hero-section-9";
import { Heart, Activity, MessageCircle } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { apiUrl } from "@/lib/api";

function scrollToSection(id: string) {
  const el = document.getElementById(id);
  el?.scrollIntoView({ behavior: "smooth" });
}

export function HomeHero() {
  const { user } = useAuth();

  const actions = [
    {
      text: "Get Assessment",
      onClick: () => scrollToSection("assessment"),
      variant: "default" as const,
    },
    {
      text: "Ask a question",
      onClick: () => scrollToSection("ask"),
      variant: "outline" as const,
    },
    ...(!user
      ? [
          {
            text: "Sign in with Google" as const,
            onClick: () => {
              window.location.href = apiUrl("api/auth/google");
            },
            variant: "outline" as const,
          },
        ]
      : []),
  ];

  const heroData = {
    title: (
      <>
        Know your risk.
        <br />
        Take control of your heart health.
      </>
    ),
    subtitle:
      "Assess your blood pressure stage with our ML model, get AI-powered diet and lifestyle suggestions, and chat with an assistant—all in one place.",
    actions,
    stats: [
      {
        value: "4 stages",
        label: "Risk levels",
        icon: <Heart className="h-5 w-5 text-muted-foreground" />,
      },
      {
        value: "AI + ML",
        label: "Recommendations",
        icon: <Activity className="h-5 w-5 text-muted-foreground" />,
      },
      {
        value: "Chat",
        label: "24/7 assistant",
        icon: <MessageCircle className="h-5 w-5 text-muted-foreground" />,
      },
    ],
    images: [
      "https://images.unsplash.com/photo-1576091160399-112ba8d25d1d?q=80&w=2070&auto=format&fit=crop",
      "https://images.unsplash.com/photo-1490645935967-10de6ba17061?q=80&w=2053&auto=format&fit=crop",
      "https://images.unsplash.com/photo-1505751172876-fa1923c5c528?q=80&w=2070&auto=format&fit=crop",
    ],
  };

  return (
    <section id="home" className="scroll-mt-20">
      <HeroSection
        title={heroData.title}
        subtitle={heroData.subtitle}
        actions={heroData.actions}
        stats={heroData.stats}
        images={heroData.images}
      />
    </section>
  );
}
