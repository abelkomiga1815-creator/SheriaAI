"use client";
export const dynamic = "force-dynamic";
import Shell from "@/components/shell/Shell";
import SettingsForm from "@/components/settings/SettingsForm";

export default function SettingsPage() {
  return (
    <Shell title="Mipangilio / Settings">
      <SettingsForm />
    </Shell>
  );
}
