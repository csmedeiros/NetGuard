"use client";

import useAuthorized from "@/app/(dashboard)/hooks/useAuthorized";
import DlpOverviewView from "./_components/DlpOverviewView";

export default function DlpPage() {
  const { accessToken } = useAuthorized();
  return <DlpOverviewView accessToken={accessToken} />;
}
