import { Workspace } from '@/components/ecg/workspace';
export default async function WorkspacePage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <Workspace key={id} id={id} />;
}
