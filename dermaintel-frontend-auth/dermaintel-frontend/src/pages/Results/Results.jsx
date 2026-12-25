import { useEffect, useMemo, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import Container from '../../components/layout/Container';
import PageSection from '../../components/layout/PageSection';
import Card from '../../components/ui/Card';
import Badge from '../../components/ui/Badge';
import Button from '../../components/ui/Button';
import EmptyState from '../../components/ui/EmptyState';
import ExplainabilityViewer from './ExplainabilityViewer';
import {
  IconScan,
  IconThermometer,
  IconDroplet,
  IconSun,
  IconWind,
  IconActivity,
  IconInbox,
  IconCheckCircle,
} from '../../components/ui/icons';
import {
  conditionTone,
  generateRiskExplanation,
  normalizeTier,
  formatTierLabel,
  formatConfidence,
  SUPPORTED_CONDITIONS,
} from '../../data/analysisData';
import './Results.css';

const RECOMMENDATION_SECTIONS = [
  { key: 'morning_routine', prefix: 'morning', title: 'Morning Routine', emoji: '🌞' },
  { key: 'evening_routine', prefix: 'evening', title: 'Evening Routine', emoji: '🌙' },
  { key: 'product_categories', prefix: 'products', title: 'Recommended Products', emoji: '🧴' },
  { key: 'home_care', prefix: 'home care', title: 'Home-Care Practices', emoji: '🏡' },
  { key: 'avoid', prefix: 'avoid', title: 'Things to Avoid', emoji: '🚫' },
  { key: 'lifestyle', prefix: 'lifestyle', title: 'Lifestyle Guidance', emoji: '🥗' },
  {
    key: 'consult_dermatologist',
    prefix: 'when to consult',
    title: 'When to Consult a Dermatologist',
    emoji: '🩺',
  },
];

const RECOMMENDATION_SECTION_BY_PREFIX = new Map(
  RECOMMENDATION_SECTIONS.map((section) => [section.prefix, section]),
);

/**
 * Best-effort, generic text for one entry of the backend's
 * `recommendation` array. The backend contract doesn't pin down
 * whether entries are plain strings or objects, so this renders
 * whatever is actually there without inventing categories, tags, or
 * other fields that aren't in the response.
 */
function recommendationText(item) {
  if (typeof item === 'string') return item;
  if (item && typeof item === 'object') {
    const candidate = item.text ?? item.title ?? item.message ?? item.description ?? item.recommendation;
    if (typeof candidate === 'string') return candidate;
    try {
      return JSON.stringify(item);
    } catch {
      return String(item);
    }
  }
  return String(item);
}

function groupRecommendations(items) {
  const grouped = new Map(
    RECOMMENDATION_SECTIONS.map((section) => [section.key, { ...section, items: [] }]),
  );
  const additionalGuidance = [];

  items.forEach((item) => {
    const text = recommendationText(item).trim();
    const match = /^([^:]+):\s*(.*)$/.exec(text);
    const section = match
      ? RECOMMENDATION_SECTION_BY_PREFIX.get(match[1].trim().toLowerCase())
      : null;

    if (section) {
      grouped.get(section.key).items.push(match[2].trim() || text);
    } else {
      additionalGuidance.push(text);
    }
  });

  const sections = RECOMMENDATION_SECTIONS
    .map((section) => grouped.get(section.key))
    .filter((section) => section.items.length > 0);

  if (additionalGuidance.length > 0) {
    sections.push({
      key: 'additional_guidance',
      title: 'Additional Guidance',
      emoji: null,
      items: additionalGuidance,
    });
  }

  return sections;
}

/**
 * Results
 *
 * Renders the real prediction returned by the Express backend
 * (POST /api/predict), handed off via router state from the
 * Processing page — or, when reached from Prediction History's
 * "View" action, a previously recorded entry from GET
 * /api/predictions. If neither is present (e.g. this route was
 * opened directly), shows an empty state instead of fabricating a
 * result.
 */
export default function Results() {
  const location = useLocation();
  const { data, image } = location.state ?? {};
  const [previewUrl, setPreviewUrl] = useState(null);

  useEffect(() => {
    if (!image) {
      setPreviewUrl(null);
      return undefined;
    }
    const url = URL.createObjectURL(image);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [image]);

  const receivedAt = useMemo(() => data?.createdAt ?? new Date().toISOString(), [data]);

  if (!data) {
    return (
      <Container>
        <PageSection
          eyebrow="Report"
          title="Analysis Results"
          description="Classification, risk score, model explanation, and recommendations from a submitted skin image."
        />
        <Card padding="lg">
          <EmptyState
            icon={<IconInbox />}
            title="No analysis to show"
            description="Run a new analysis from Scan & Analyze, or open a past result from Prediction History."
            action={
              <Button as={Link} to="/scan" variant="primary" iconLeft={<IconScan />}>
                Go to Scan &amp; Analyze
              </Button>
            }
          />
        </Card>
      </Container>
    );
  }

  const condition = data.condition;
  const confidence = formatConfidence(data.confidence);
  const riskScore = Number(data.severityScore);
  const clampedScore = Number.isFinite(riskScore) ? Math.min(100, Math.max(0, riskScore)) : 0;
  const tierRaw = data.tier;
  const tierTone = normalizeTier(tierRaw, riskScore);
  const environment = {
    temperature: data.environment?.temperature,
    humidity: data.environment?.humidity,
    uvIndex: data.environment?.uvIndex,
    aqi: data.environment?.aqi,
    stress: data.stress,
  };
  const recommendations = Array.isArray(data.recommendation) ? data.recommendation : [];
  const recommendationSections = groupRecommendations(recommendations);
  const isHealthy = condition === 'Healthy';
  const recommendationTier = ['Low', 'Medium', 'High'].includes(tierRaw) ? tierRaw : null;
  const swatchTone = conditionTone(condition);

  const analyzedLabel = new Date(receivedAt).toLocaleString(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  });

  return (
    <Container>
      <PageSection
        eyebrow="Report"
        title="Analysis Results"
        description="Classification, risk score, model explanation, and recommendations from the submitted skin image."
        action={
          <Button as={Link} to="/scan" variant="primary" iconLeft={<IconScan />}>
            New Analysis
          </Button>
        }
      />

      <div className="results-meta">
        <span className="results-meta__item mono">Analyzed: {analyzedLabel}</span>
        {Number.isFinite(Number(data.processingTimeMs)) ? (
          <span className="results-meta__item mono">Processed in {Math.round(Number(data.processingTimeMs))} ms</span>
        ) : null}
        {data.ttaApplied ? (
          <Badge tone="accent" dot>
            <IconCheckCircle width={12} height={12} /> TTA Applied
          </Badge>
        ) : null}
      </div>

      <Card padding="md" className="results-disclaimer">
        <span className="results-disclaimer__label">Research Prototype Disclaimer</span>
        <p className="results-disclaimer__text">
          DERMAINTEL is a research prototype for AI-assisted skin analysis. It does not replace a professional
          dermatological examination, and this result is not a medical diagnosis. Consult a licensed clinician for
          any health concerns.
        </p>
      </Card>

      <div className="results-grid">
        <div className="results-col">
          <Card eyebrow="Submitted Image" title="Skin Image" padding="lg">
            <div className="results-image">
              {previewUrl ? (
                <img src={previewUrl} alt="Submitted skin scan" className="results-image__photo" />
              ) : (
                <div className={`results-image__swatch results-image__swatch--${swatchTone}`} aria-hidden="true" />
              )}
              <div className="results-image__meta">
                <div className="results-image__name">{image ? image.name : 'Original image not stored'}</div>
                <p className="results-image__caption">
                  {image
                    ? 'This preview is generated locally and is not retained after navigating away.'
                    : 'The backend does not persist the original uploaded image, so it cannot be shown for a past result.'}
                </p>
              </div>
            </div>
          </Card>

          <Card eyebrow="Classification" title="Predicted Condition" padding="lg">
            <div className="results-condition">
              <h3 className="results-condition__name">{condition}</h3>
              <div className="results-confidence">
                <div className="results-confidence__header">
                  <span>Model Decision Confidence</span>
                  <span className="mono results-confidence__value">
                    {confidence !== null ? `${confidence.toFixed(1)}%` : 'N/A'}
                  </span>
                </div>
                <div className="results-confidence__track">
                  <div
                    className="results-confidence__fill"
                    style={{ width: `${confidence !== null ? Math.min(100, Math.max(0, confidence)) : 0}%` }}
                  />
                </div>
              </div>
            </div>

            <div className="results-supported">
              <span className="results-supported__label">Supported Conditions</span>
              <div className="results-supported__list">
                {SUPPORTED_CONDITIONS.map((item) => (
                  <Badge key={item} tone={item === condition ? conditionTone(item) : 'neutral'}>
                    {item}
                  </Badge>
                ))}
              </div>
            </div>
          </Card>

          <Card eyebrow="Risk" title="Risk / Severity Score" padding="lg">
            <div className="results-risk">
              <div className="results-risk__headline">
                <div className="results-risk__score mono">
                  {Number.isFinite(riskScore) ? Math.round(riskScore) : '—'}
                  <span className="results-risk__score-max">/100</span>
                </div>
                {!isHealthy ? <Badge tone={tierTone}>{formatTierLabel(tierRaw)} Risk</Badge> : null}
              </div>

              <div className="results-risk__bar-track">
                <span className="results-risk__bar-segment results-risk__bar-segment--low" />
                <span className="results-risk__bar-segment results-risk__bar-segment--moderate" />
                <span className="results-risk__bar-segment results-risk__bar-segment--elevated" />
                <span className="results-risk__bar-marker" style={{ left: `${clampedScore}%` }} />
              </div>
              <div className="results-risk__bar-scale mono">
                <span>0 · Low</span>
                <span>34 · Moderate</span>
                <span>67 · Elevated</span>
              </div>

              <p className="results-risk__explanation">{generateRiskExplanation(environment, tierTone)}</p>
              <p className="results-risk__note">
                This score and tier come directly from the DERMAINTEL MLP risk model. It is illustrative only and is
                not a clinical severity assessment.
              </p>
            </div>
          </Card>
        </div>

        <div className="results-col">
          <Card eyebrow="Context" title="Environmental Context Summary" padding="lg">
            <div className="results-env-grid">
              <div className="results-env-item">
                <span className="results-env-icon">
                  <IconThermometer />
                </span>
                <div>
                  <div className="results-env-value mono">{environment.temperature}°C</div>
                  <div className="results-env-label">Temperature</div>
                </div>
              </div>
              <div className="results-env-item">
                <span className="results-env-icon">
                  <IconDroplet />
                </span>
                <div>
                  <div className="results-env-value mono">{environment.humidity}% RH</div>
                  <div className="results-env-label">Humidity</div>
                </div>
              </div>
              <div className="results-env-item">
                <span className="results-env-icon">
                  <IconSun />
                </span>
                <div>
                  <div className="results-env-value mono">UV {environment.uvIndex}</div>
                  <div className="results-env-label">UV Index</div>
                </div>
              </div>
              <div className="results-env-item">
                <span className="results-env-icon">
                  <IconWind />
                </span>
                <div>
                  <div className="results-env-value mono">AQI {environment.aqi}</div>
                  <div className="results-env-label">Air Quality Index</div>
                </div>
              </div>
              <div className="results-env-item">
                <span className="results-env-icon">
                  <IconActivity />
                </span>
                <div>
                  <div className="results-env-value mono">{environment.stress}/10</div>
                  <div className="results-env-label">Stress Level</div>
                </div>
              </div>
            </div>
          </Card>

          <Card padding="lg">
            <ExplainabilityViewer
              imageSrc={previewUrl}
              gradcamSrc={data.gradcam || null}
              swatchTone={swatchTone}
              conditionLabel={condition}
            />
          </Card>
        </div>
      </div>

      <PageSection
        eyebrow="Guidance"
        title="Recommendations"
        description={
          isHealthy
            ? 'Simple, positive habits to support skin comfort and help you notice changes.'
            : 'Practical routines and safety guidance for the predicted condition and recommendation level.'
        }
      >
        {recommendations.length > 0 ? (
          <div className={`results-recommendations${isHealthy ? ' results-recommendations--healthy' : ''}`}>
            <div className="results-recommendations__intro">
              <div>
                <span className="results-recommendations__eyebrow">
                  {isHealthy ? 'Skin wellness' : 'Guidance for predicted result'}
                </span>
                <h3 className="results-recommendations__title">
                  {isHealthy ? 'Keep up the good care' : `${condition} care guidance`}
                </h3>
                <p className="results-recommendations__summary">
                  {isHealthy
                    ? 'Your image was classified as Healthy. Maintain comfortable routines and keep an eye out for changes.'
                    : 'This recommendation level guides how to monitor and when to seek advice; it is not a confirmed diagnosis or validated measure of severity.'}
                </p>
              </div>
              {!isHealthy && recommendationTier ? (
                <span
                  className={`results-recommendations__tier results-recommendations__tier--${recommendationTier.toLowerCase()}`}
                  aria-label={`${recommendationTier} recommendation level`}
                >
                  <span className="results-recommendations__tier-dot" aria-hidden="true" />
                  {recommendationTier} guidance
                </span>
              ) : null}
            </div>

            <div className="results-recommendations__disclaimer" role="note">
              <strong>Educational guidance only.</strong> The automated result is not a medical diagnosis and does
              not replace advice from a qualified healthcare professional. If symptoms are severe, sudden, spreading
              or worrying, seek medical care whatever your risk level.
            </div>

            <div className="results-recommend-sections">
              {recommendationSections.map((section) => {
                const heading = (
                  <span className="results-recommend-section__heading">
                    {section.emoji ? (
                      <span className="results-recommend-section__emoji" aria-hidden="true">
                        {section.emoji}
                      </span>
                    ) : null}
                    <span>{section.title}</span>
                  </span>
                );
                const recommendationsList = (
                  <ul className="results-recommend-section__list">
                    {section.items.map((recommendation, index) => {
                      const productLabelEnd = section.key === 'product_categories'
                        ? recommendation.indexOf(':')
                        : -1;

                      return (
                        <li key={`${section.key}-${index}`}>
                          {productLabelEnd > 0 && productLabelEnd < 40 ? (
                            <>
                              <strong>{recommendation.slice(0, productLabelEnd + 1)}</strong>
                              {recommendation.slice(productLabelEnd + 1)}
                            </>
                          ) : recommendation}
                        </li>
                      );
                    })}
                  </ul>
                );

                if (section.key === 'consult_dermatologist') {
                  return (
                    <section
                      className="results-recommend-section results-recommend-section--consult"
                      key={section.key}
                      aria-labelledby={`recommendation-${section.key}`}
                    >
                      <h3 id={`recommendation-${section.key}`} className="results-recommend-section__static-heading">
                        {heading}
                      </h3>
                      {recommendationsList}
                    </section>
                  );
                }

                return (
                  <details
                    className={`results-recommend-section${section.key === 'additional_guidance' ? ' results-recommend-section--additional' : ''}`}
                    key={section.key}
                    open={section.key === 'morning_routine'}
                  >
                    <summary className="results-recommend-section__summary">{heading}</summary>
                    {recommendationsList}
                  </details>
                );
              })}
            </div>
          </div>
        ) : (
          <Card padding="lg">
            <p className="results-recommend-empty">The backend did not return any recommendations for this result.</p>
          </Card>
        )}
      </PageSection>
    </Container>
  );
}
