from app.models.schemas import GeneratedResumeData
from app.services import ats_engine


def test_spacing_and_separator_variants_share_keyword_key():
    base = ats_engine.keywords('熟悉 Vue3 开发')
    assert set(ats_engine.keywords('熟悉 Vue 3 开发').keys()) == set(base.keys())
    assert set(ats_engine.keywords('熟悉 vue-3 开发').keys()) == set(base.keys())
    assert set(ats_engine.keywords('熟悉 vue 3 开发').keys()) == set(base.keys())


def test_compound_terms_and_aliases_normalize_to_same_key():
    pairs = [
        ('Node.js', 'Node JS'),
        ('Spring Boot', 'springboot'),
        ('Spring Cloud', 'spring-cloud'),
        ('React Native', 'react-native'),
        ('K8s', 'Kubernetes'),
        ('PostgreSQL', 'postgres'),
        ('Vue.js', 'Vue'),
    ]
    for left, right in pairs:
        assert ats_engine.keywords(left).keys() == ats_engine.keywords(right).keys(), (left, right)


def test_analyze_matches_spacing_variant_in_resume_and_jd():
    resume = GeneratedResumeData(personalInfo={'name': '李'}, summary='使用 Vue3 与 Node.js 开发',
                                 projects=[], workExperience=[], skills=[], honors=[], education=[])
    _, summary, _, evidence = ats_engine.analyze(resume, '要求熟悉 Vue 3 与 Node JS')
    assert summary.coverageRate == 1.0
    assert summary.missingKeywords == []
    assert {item.jdRequirement for item in evidence} == {'Vue3', 'Node.js'}


def test_fact_grounding_accepts_spacing_variant_and_still_flags_new_terms():
    resume = GeneratedResumeData(personalInfo={'name': '李'}, summary='使用 Vue3 开发前端',
                                 projects=[], workExperience=[], skills=[], honors=[], education=[])
    status, warnings = ats_engine.check_fact_grounding(resume, '', '使用 Vue 3 并掌握 Redis')
    assert status == 'needs_confirmation'
    assert warnings == ['Redis']


def test_existing_terms_are_not_changed():
    assert ats_engine.keywords('C++ FastAPI RTOS') == {
        'c++': 'C++', 'fastapi': 'FastAPI', 'rtos': 'RTOS'}
