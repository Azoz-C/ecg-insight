import { Report } from '@/components/report';
export default async function ReportPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <Report id={id} />;
}
