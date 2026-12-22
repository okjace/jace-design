import { redirect } from 'next/navigation';
import { getUser } from '@/lib/auth';
import CreateHub from '@/components/CreateHub';

export const metadata = { title: 'Create a design' };
export const dynamic = 'force-dynamic';

export default async function NewPage({ searchParams }) {
  const user = await getUser();
  if (!user) {
    // keep ?import=… (a video from the desktop app) through signing in
    const sp = await searchParams;
    const q = new URLSearchParams(Object.entries(sp || {}).filter(([, v]) => typeof v === 'string')).toString();
    redirect(`/api/auth/login?next=${encodeURIComponent(q ? `/new?${q}` : '/new')}`);
  }
  return <CreateHub />;
}
