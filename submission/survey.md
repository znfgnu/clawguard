# Answers for the OpenShell feedback survey

AI generated, human not verified.

Survey: https://dev.to/survey/openshell-feedback-survey-9c7dbf60. Sending it before the deadline is required for the
North Pole Security award; each answer is optional. The facts match the feedback section of the article.

**1. What worked particularly well in your experience with OpenShell?**

> Failing closed really works: in an early probe I tried a compressed body, a verdict that came too late and a middleware that was switched
> off, and every message was blocked. Refusals are machine-readable and carry my own reason code, so my agent can learn why
> a message was stopped and correct it. With one setting,
> additional_ca_bundle, my middleware can check HTTPS traffic to a server with a certificate from a company CA, without any
> change to its code. For on-premises systems this matters most.

**2. Where did you encounter friction, and what would you like to see improved?**

> Core releases no longer include deb packages or the Docker driver, and the package I needed exists only as a prerelease
> under a rolling tag. I would like a versioned stable package. L7 enforcement defaults to "audit", which logs violations but
> lets them through; for a security tool I would prefer the strict default. Middleware selects hosts but not ports, so with a
> model and an API on one host I had to skip the model traffic by port in my own code.

**3. How likely are you to keep building with OpenShell (1-10)?** Your choice.

**4. Join a virtual discussion with NVIDIA?** Your choice. Answering yes means that NVIDIA may contact you.
