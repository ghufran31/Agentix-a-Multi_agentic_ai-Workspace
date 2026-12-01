
import { LandingNavbar } from "@/components/landing/LandingNavbar"
import { LandingHero } from "@/components/landing/LandingHero"
import { LandingFeatures } from "@/components/landing/LandingFeatures"
import { LandingFooter } from "@/components/landing/LandingFooter"

export function LandingPage() {
  return (
    <div className="min-h-screen bg-[#050810] text-white overflow-hidden relative">

      <div className="absolute top-[-150px] left-1/4 w-[600px] h-[600px] bg-indigo-600/20 rounded-full blur-[140px] pointer-events-none" />

      <div className="absolute bottom-[-100px] right-[-100px] w-[600px] h-[600px] bg-violet-600/15 rounded-full blur-[140px] pointer-events-none" />

      <div className="absolute inset-0 grid-pattern opacity-[0.12] pointer-events-none" />

      <LandingNavbar />

      <main className="relative z-10">
        <LandingHero />
        <LandingFeatures />
      </main>

      <LandingFooter />

    </div>
  )
}
