#!/usr/bin/env node
import * as cdk from 'aws-cdk-lib'
import { NetworkStack } from '../lib/network-stack'
import { DataStack } from '../lib/data-stack'
import { AppStack } from '../lib/app-stack'
import { EdgeStack } from '../lib/edge-stack'

const app = new cdk.App()
// Deployment identifiers are not committed: pass them as -c context (see README).
const required = (key: string): string => {
  const value = app.node.tryGetContext(key) as string | undefined
  if (!value) throw new Error(`Missing context: pass -c ${key}=<value>`)
  return value
}
const account = required('account')
const seoul = { account, region: 'ap-northeast-2' }
const useast1 = { account, region: 'us-east-1' }
// Name on the ALB certificate, which CloudFront also connects with. It is deployment data, so it is
// not committed; synth fails without it instead of replacing the live certificate with a placeholder.
const originDomainName = required('originDomainName')

const network = new NetworkStack(app, 'AskDocsDemoNetwork', { env: seoul })
const data = new DataStack(app, 'AskDocsData', { env: seoul })
const appStack = new AppStack(app, 'AskDocsAppDemo', {
  env: seoul,
  originDomainName,
  vpc: network.vpc,
  albSecurityGroup: network.albSecurityGroup,
  bucket: data.bucket,
  conversationTable: data.conversationTable,
})
appStack.addStackDependency(network)
appStack.addStackDependency(data)

// us-east-1 holds CloudFront (global), WAF (CLOUDFRONT scope) and the www cert.
// The ALB lives in Seoul, so its ARN and SG id are passed as context after AskDocsAppDemo deploys.
const albArn = app.node.tryGetContext('albArn') as string | undefined
const albSgId = app.node.tryGetContext('albSecurityGroupId') as string | undefined
const albDnsName = app.node.tryGetContext('albDnsName') as string | undefined
const vpcId = app.node.tryGetContext('vpcId') as string | undefined
if (albArn && albSgId && albDnsName && vpcId) {
  new EdgeStack(app, 'AskDocsEdge', { env: useast1, originDomainName, deployRoleName: required('deployRoleName'), albArn, albSgId, albDnsName, vpcId })
}
app.synth()
