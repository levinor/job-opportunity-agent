
from models.job_opportunity import JobOpportunity


class JobScorer:

    def score(
        self,
        job: JobOpportunity
    ) -> int:

        score = 50

        title = (
            job.title or ""
        ).lower()

        # Muy alineado contigo

        if "principal" in title:
            score += 30

        if "staff" in title:
            score += 30

        if "architect" in title:
            score += 25

        if "architecture" in title:
            score += 25

        if "tech lead" in title:
            score += 20

        elif "lead" in title:
            score += 10

        if ".net" in title:
            score += 10

        if "azure" in title:
            score += 10

        if "cloud" in title:
            score += 10

        if "software engineer" in title:
            score += 5
        
        if "principal engineer" in title:
            score += 10

        if "staff engineer" in title:
            score += 10

        # Menos alineado

        if "manager" in title:
            score -= 20

        if "director" in title:
            score -= 30

        if "sales" in title:
            score -= 50

        if "payroll" in title:
            score -= 50

        if "account" in title:
            score -= 30

        if "procurement" in title:
            score -= 40


        return max(
            0,
            min(
                score,
                100
            )
        )