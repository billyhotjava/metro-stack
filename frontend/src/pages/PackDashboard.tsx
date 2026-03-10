import { Card, Col, List, Row, Space, Statistic, Tag, Typography } from "antd";

const skills = [
  "metro-contract-validate",
  "metro-dataset-build",
  "metro-model-train",
  "metro-alert-score",
  "metro-threshold-tune",
  "metro-drift-retrain",
  "metro-root-cause-explain",
  "metro-ops-feedback-loop",
  "metro-rollout-capacity",
  "metro-acceptance-gate",
];

const objects = [
  "metro:line",
  "metro:station",
  "metro:device",
  "metro:anomaly-event",
  "metro:model-version",
  "metro:ops-ticket",
];

export default function PackDashboard() {
  return (
    <Space direction="vertical" size={16} style={{ width: "100%" }}>
      <Card>
        <Space direction="vertical" size={4}>
          <Typography.Title level={3} style={{ margin: 0 }}>
            Metro AppPack
          </Typography.Title>
          <Typography.Text type="secondary">
            DTS expert mode remote frontend for metro MLOps, anomaly scoring, rollout, and acceptance workflows.
          </Typography.Text>
          <Space wrap>
            <Tag color="blue">Pack ID: metro-pack</Tag>
            <Tag color="green">Version: 3.0.1</Tag>
            <Tag color="orange">Industry: Metro</Tag>
          </Space>
        </Space>
      </Card>
      <Row gutter={[16, 16]}>
        <Col xs={24} md={8}>
          <Card>
            <Statistic title="RPC Skills" value={skills.length} />
          </Card>
        </Col>
        <Col xs={24} md={8}>
          <Card>
            <Statistic title="Ontology Objects" value={objects.length} />
          </Card>
        </Col>
        <Col xs={24} md={8}>
          <Card>
            <Statistic title="Execution Model" value="RPC + Remote" />
          </Card>
        </Col>
      </Row>
      <Row gutter={[16, 16]}>
        <Col xs={24} lg={14}>
          <Card title="Skill Surface">
            <List
              dataSource={skills}
              renderItem={(item) => (
                <List.Item>
                  <Typography.Text code>{item}</Typography.Text>
                </List.Item>
              )}
            />
          </Card>
        </Col>
        <Col xs={24} lg={10}>
          <Card title="Ontology Seed">
            <List
              dataSource={objects}
              renderItem={(item) => (
                <List.Item>
                  <Typography.Text code>{item}</Typography.Text>
                </List.Item>
              )}
            />
          </Card>
        </Col>
      </Row>
    </Space>
  );
}
