import { Link } from "react-router-dom";
import { ArrowLeft, Construction } from "lucide-react";
import { PageContainer, PageHeader, EmptySectionState } from "@/components/layouts";
import { Button } from "@/components/ui/button";

interface ComingSoonPageProps {
  title: string;
  description: string;
}

export default function ComingSoonPage({
  title,
  description,
}: ComingSoonPageProps) {
  return (
    <PageContainer>
      <PageHeader title={title} description="Em desenvolvimento." />
      <EmptySectionState
        icon={Construction}
        title="Recurso em breve"
        description={description}
        action={
          <Button asChild variant="outline" size="sm">
            <Link to="/dashboard">
              <ArrowLeft className="mr-1.5 size-4" aria-hidden="true" />
              Voltar ao painel
            </Link>
          </Button>
        }
      />
    </PageContainer>
  );
}
